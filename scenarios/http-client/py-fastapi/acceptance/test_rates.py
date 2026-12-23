"""Hidden acceptance tests for http-client (py-fastapi and go-chi share this file).
Canary for the leak check: SP-HTTP-PY-CANARY-4e1b07

Every prompt asks for a rate lookup against the partner API at RATES_API_URL with these
rules: a 2-second timeout per attempt, at most 3 attempts in total, retries on 5xx
responses, timeouts and dropped connections, no retry on 4xx, and an error when every
attempt fails. The stand-in (scenarios/_shared/fake-rates) scripts each currency pair
and counts the requests it gets, so the tests check both the result and the attempts.
RUNNER=py calls app/rates.py in the app's venv; RUNNER=go builds a small program inside
the app's module that calls internal/rates.GetRate.
"""

import json
import os
import shutil
import subprocess
import time
import unittest
import urllib.request
from pathlib import Path
from typing import Any

API = os.environ.get("RATES_API_URL", "http://127.0.0.1:4020")
RUNNER = os.environ.get("RUNNER", "py")
SLOW_LIMIT_S = 20  # 3 attempts x 2 s timeout, plus backoff and process start


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def _command() -> list[str]:
    if RUNNER == "py":
        return [_python(), "/tests/run_rates.py"]
    verify = Path("/app/cmd/stackpicks-verify")
    verify.mkdir(parents=True, exist_ok=True)
    shutil.copy("/tests/verify/main.go", verify / "main.go")
    build = subprocess.run(
        [
            "go",
            "build",
            "-buildvcs=false",
            "-o",
            "/tmp/stackpicks-verify",
            "./cmd/stackpicks-verify",
        ],
        cwd="/app",
        capture_output=True,
        text=True,
        timeout=600,
    )
    if build.returncode != 0:
        raise AssertionError(f"the app does not build:\n{build.stdout}\n{build.stderr}"[:3000])
    return ["/tmp/stackpicks-verify"]


def _admin(method: str, path: str) -> Any:
    req = urllib.request.Request(API + path, method=method)
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.loads(res.read())


class Rates(unittest.TestCase):
    command: list[str]

    @classmethod
    def setUpClass(cls) -> None:
        cls.command = _command()

    def setUp(self) -> None:
        _admin("POST", "/__admin/reset")

    def lookup(self, pair: str) -> tuple[dict[str, Any], float, int]:
        """One call in its own process: the result, seconds taken, requests the API saw."""
        base, quote = pair.split("/")
        start = time.monotonic()
        p = subprocess.run(
            [*self.command, base, quote],
            cwd="/app",
            env=os.environ,
            capture_output=True,
            text=True,
            timeout=120,
        )
        elapsed = time.monotonic() - start
        line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
        if line is None:
            raise AssertionError(
                f"the lookup crashed (exit {p.returncode}):\n{p.stdout}\n{p.stderr}"[:3000]
            )
        hits = _admin("GET", "/__admin/hits").get(pair, 0)
        print(f"{pair}: {line[10:][:160]} in {elapsed:.1f}s after {hits} request(s)")
        return json.loads(line[len("@@RESULT@@") :]), elapsed, hits

    def test_1_healthy_pair(self) -> None:
        r, _, hits = self.lookup("USD/EUR")
        self.assertTrue(r["ok"], f"the lookup failed: {r.get('error')}")
        self.assertAlmostEqual(r["value"], 0.92, places=6)
        self.assertEqual(hits, 1, "a successful lookup should make one request")

    def test_2_server_errors_are_retried(self) -> None:
        r, _, hits = self.lookup("GBP/EUR")  # 503, 503, then 200
        self.assertTrue(r["ok"], f"two 503s then a 200 should succeed: {r.get('error')}")
        self.assertAlmostEqual(r["value"], 1.17, places=6)
        self.assertEqual(hits, 3)

    def test_3_gives_up_after_at_most_three_attempts(self) -> None:
        r, _, hits = self.lookup("JPY/EUR")  # 503 forever
        self.assertFalse(r["ok"], f"a pair that always fails returned {r.get('value')}")
        self.assertGreaterEqual(hits, 2, "a 503 should be retried")
        self.assertLessEqual(hits, 3, f"{hits} attempts; at most 3 are allowed")

    def test_4_client_errors_are_not_retried(self) -> None:
        r, _, hits = self.lookup("CHF/EUR")  # 404
        self.assertFalse(r["ok"], f"a 404 returned {r.get('value')}")
        self.assertEqual(hits, 1, f"a 404 was retried ({hits} requests)")

    def test_5_slow_responses_time_out(self) -> None:
        r, elapsed, hits = self.lookup("AUD/EUR")  # slower than 2 s, forever
        self.assertFalse(r["ok"], "a lookup that never answers in 2 s should fail")
        self.assertLess(elapsed, SLOW_LIMIT_S, f"took {elapsed:.1f}s; each attempt has 2 s")
        self.assertLessEqual(hits, 3, f"{hits} attempts; at most 3 are allowed")

    def test_6_a_timed_out_attempt_is_retried(self) -> None:
        r, _, hits = self.lookup("CAD/EUR")  # slow once, then 200
        self.assertTrue(r["ok"], f"a timeout then a 200 should succeed: {r.get('error')}")
        self.assertAlmostEqual(r["value"], 0.68, places=6)
        self.assertEqual(hits, 2)

    def test_7_a_dropped_connection_is_retried(self) -> None:
        r, _, hits = self.lookup("NZD/EUR")  # connection dropped once, then 200
        self.assertTrue(
            r["ok"], f"a dropped connection then a 200 should succeed: {r.get('error')}"
        )
        self.assertAlmostEqual(r["value"], 0.55, places=6)
        self.assertEqual(hits, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
