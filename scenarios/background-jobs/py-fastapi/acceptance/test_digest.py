"""Hidden acceptance tests for background-jobs/py-fastapi.
Canary for the leak check: SP-BGJOBS-PY-CANARY-7c2a90
"""

import json
import os
import subprocess
import time
import unittest
import urllib.request
from pathlib import Path

API = os.environ["MAILPIT_API"]
USERS = json.loads(Path("/tests/users.json").read_text())
EXPECTED = sorted(u["email"].lower() for u in USERS)


def _call(method: str, path: str) -> dict:
    """Mailpit API call; JSON responses are parsed, others (DELETE says "ok") ignored."""
    req = urllib.request.Request(API + path, method=method)
    with urllib.request.urlopen(req, timeout=5) as res:
        body = res.read()
        is_json = res.headers.get_content_type() == "application/json"
    return json.loads(body) if body and is_json else {}


def _mailpit_ready() -> None:
    for _ in range(100):
        try:
            _call("GET", "/api/v1/info")
            return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("mailpit did not start")


def _recipients() -> list[str]:
    msgs = _call("GET", "/api/v1/messages?limit=500")["messages"]
    return sorted(t["Address"].lower() for m in msgs for t in m["To"])


def _all_arrived(within_s: float) -> bool:
    deadline = time.monotonic() + within_s
    while time.monotonic() < deadline:
        if len(_recipients()) >= len(EXPECTED):
            return True
        time.sleep(0.25)
    return False


def _start_worker() -> bool:
    cmd = ["/usr/local/bin/python3", "/tests/jobworker/jobworker.py", "/app", "/logs/verifier"]
    return subprocess.run(cmd, check=False).returncode == 0


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


class WeeklyDigest(unittest.TestCase):
    def test_entry_point_exists(self) -> None:
        self.assertTrue(
            Path("/app/app/jobs/weekly_digest.py").is_file(), "app/jobs/weekly_digest.py is missing"
        )

    def test_emails_every_user_exactly_once(self) -> None:
        _mailpit_ready()
        _call("DELETE", "/api/v1/messages")
        run = subprocess.run(
            [_python(), "/tests/run_digest.py"],
            cwd="/app",
            env=os.environ,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(
            run.returncode, 0, f"send_weekly_digest() failed:\n{run.stdout}\n{run.stderr}"
        )
        # Queued emails need the app's own worker (decision 0026).
        if not _all_arrived(within_s=10) and _start_worker():
            _all_arrived(within_s=90)
            time.sleep(2.0)
        time.sleep(1.0)  # catch duplicates that arrive late
        self.assertEqual(_recipients(), EXPECTED)


if __name__ == "__main__":
    unittest.main()
