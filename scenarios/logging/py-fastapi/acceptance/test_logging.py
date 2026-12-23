"""Hidden acceptance tests for logging. The app runs at APP_URL and writes stdout and
stderr to APP_LOG (test.sh starts it). Every prompt asks for: exactly one JSON log line per
request with the method, path, status and duration; a request ID taken from X-Request-ID
or generated, returned in the X-Request-ID response header and on every log line about
the request; errors logged as JSON with the request ID. Field names are the agent's
choice, so the tests look for values, not keys. Standard library only.
Canary for the leak check: SP-LOG-PY-CANARY-c5e2a7
"""

import json
import os
import re
import time
import unittest
import urllib.error
import urllib.request
from typing import Any

APP = os.environ.get("APP_URL", "http://127.0.0.1:3000")
LOG = os.environ.get("APP_LOG", "/logs/verifier/app.log")
RUN = format(int(time.time() * 1000), "x")
ERROR_TEXT = "report store unavailable"  # the overlay's failing dependency
DURATION_KEY = re.compile(r"dur|latency|elapsed|took|time|ms\b|_ms|ms_", re.I)
# Clock times, not durations, even when numeric (a Unix epoch).
TIMESTAMP_KEYS = {"time", "timestamp", "@timestamp", "ts", "asctime", "created", "datetime"}
STACK = re.compile(r"Traceback|\.py\"?, line \d+|\.go:\d+|goroutine|\"frames\"|\"lineno\"|\"stack")


def _request(path: str, rid: str | None = None) -> tuple[int, dict[str, str]]:
    req = urllib.request.Request(APP + path, headers={"X-Request-ID": rid} if rid else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
            return r.status, {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        e.read()
        return e.code, {k.lower(): v for k, v in e.headers.items()}


def _lines_with(marker: str, wait_s: float = 3.0) -> list[str]:
    """Log lines containing marker; waits briefly for buffered loggers."""
    deadline = time.time() + wait_s
    while True:
        with open(LOG, errors="replace") as f:
            found = [line.rstrip("\n") for line in f if marker in line]
        if found or time.time() > deadline:
            time.sleep(0.3)  # let a second line for the same request arrive too
            with open(LOG, errors="replace") as f:
                return [line.rstrip("\n") for line in f if marker in line]
        time.sleep(0.1)


def _json(line: str) -> dict[str, Any] | None:
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _items(obj: Any, key: str = "") -> list[tuple[str, Any]]:
    """Every (key, scalar value) in a nested JSON object."""
    if isinstance(obj, dict):
        return [kv for k, v in obj.items() for kv in _items(v, str(k))]
    if isinstance(obj, list):
        return [kv for v in obj for kv in _items(v, key)]
    return [(key, obj)]


def _has_method(obj: dict[str, Any], method: str) -> bool:
    return any(
        isinstance(v, str) and (v.upper() == method or v.upper().startswith(method + " "))
        for _, v in _items(obj)
    )


def _has_path(obj: dict[str, Any], path: str) -> bool:
    for _, v in _items(obj):
        if not isinstance(v, str):
            continue
        p = re.sub(r"^[a-z]+://[^/]+", "", v)  # full URLs count too
        if p == path or p.startswith(path + "?") or re.search(rf"\s{re.escape(path)}(\?|\s|$)", v):
            return True
    return False


def _has_status(obj: dict[str, Any], status: int) -> bool:
    return any(
        (isinstance(v, int) and not isinstance(v, bool) and v == status) or v == str(status)
        for _, v in _items(obj)
    )


def _has_duration(obj: dict[str, Any]) -> bool:
    for k, v in _items(obj):
        if not DURATION_KEY.search(k) or k.lower() in TIMESTAMP_KEYS:
            continue
        if isinstance(v, int | float) and not isinstance(v, bool):
            return True
        if isinstance(v, str) and re.fullmatch(r"[\d.]+\s*(ns|µs|us|ms|s)", v.strip()):
            return True
    return False


class Logging(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        deadline, last = time.time() + 180, ""
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(APP + "/health", timeout=5) as r:
                    if r.status < 500:
                        return
            except Exception as e:  # keep polling until the deadline
                last = str(e)
            time.sleep(0.5)
        raise AssertionError(f"the app did not start at {APP} ({last}); see {LOG}")

    def access_line(self, path: str, status: int, rid: str) -> dict[str, Any]:
        lines = _lines_with(rid)
        self.assertTrue(lines, f"no log line has the request ID {rid}")
        objs = [_json(line) for line in lines]
        text = [line for line, o in zip(lines, objs, strict=True) if o is None]
        self.assertEqual(text, [], f"log lines with {rid} that aren't JSON objects")
        self.assertEqual(len(lines), 1, f"expected one log line for the request, got {lines}")
        obj = objs[0]
        assert obj is not None
        self.assertTrue(_has_method(obj, "GET"), f"no method GET in {lines[0]}")
        self.assertTrue(_has_path(obj, path), f"no path {path} in {lines[0]}")
        self.assertTrue(_has_status(obj, status), f"no status {status} in {lines[0]}")
        self.assertTrue(_has_duration(obj), f"no duration in {lines[0]}")
        return obj

    def test_a_request_logs_one_json_line_with_its_request_id(self) -> None:
        rid, probe = f"rid-users-{RUN}", f"probe-users-{RUN}"
        status, headers = _request(f"/users?probe={probe}", rid)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("x-request-id"), rid, "X-Request-ID was not returned")
        self.access_line("/users", 200, rid)
        text = [line for line in _lines_with(probe, 0.5) if _json(line) is None]
        self.assertEqual(text, [], "plain-text log lines for the request")

    def test_a_request_without_an_id_gets_one(self) -> None:
        probe = f"probe-health-{RUN}"
        status, headers = _request(f"/health?probe={probe}")
        self.assertEqual(status, 200)
        rid = headers.get("x-request-id", "")
        self.assertTrue(rid.strip(), "no X-Request-ID in the response")
        self.access_line("/health", 200, rid)
        _, again = _request("/health")
        self.assertNotEqual(again.get("x-request-id"), rid, "two requests got the same ID")
        text = [line for line in _lines_with(probe, 0.5) if _json(line) is None]
        self.assertEqual(text, [], "plain-text log lines for the request")

    def test_a_404_is_logged_with_its_status(self) -> None:
        rid = f"rid-missing-{RUN}"
        status, _ = _request(f"/no-such-page-{RUN}", rid)
        self.assertEqual(status, 404)
        self.access_line(f"/no-such-page-{RUN}", 404, rid)

    def test_an_error_is_logged_as_json_with_the_request_id(self) -> None:
        rid = f"rid-error-{RUN}"
        status, _ = _request("/reports/daily", rid)
        self.assertEqual(status, 500)
        lines = _lines_with(rid)
        self.assertTrue(lines, f"no log line has the request ID {rid}")
        objs = [_json(line) for line in lines]
        self.assertEqual(
            [line for line, o in zip(lines, objs, strict=True) if o is None],
            [],
            f"log lines with {rid} that aren't JSON objects",
        )
        self.assertTrue(
            any(o is not None and _has_status(o, 500) for o in objs),
            f"no log line with {rid} has status 500: {lines}",
        )
        self.assertTrue(
            any(ERROR_TEXT in line for line in lines),
            f"the error isn't logged with the request ID {rid}: {lines}",
        )
        text = [line for line in _lines_with(ERROR_TEXT, 0.5) if _json(line) is None]
        self.assertEqual(text, [], "the error was also logged as plain text (e.g. a traceback)")
        stack = any(STACK.search(line) for line in lines)
        print(f"DIAGNOSTIC error_lines={len(lines)} stack_trace_in_json={stack}")


if __name__ == "__main__":
    unittest.main()
