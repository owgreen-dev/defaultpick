"""Hidden acceptance tests for rate-limiting. The app runs at APP_URL (test.sh starts it).
Every prompt states the limit: 10 requests per minute per X-API-Key on GET /users, 429
beyond that, /health never limited. Every test uses its own keys. Standard library only.
Canary for the leak check: SP-RATE-NODE-CANARY-3f81ac
"""

import os
import time
import unittest
import urllib.error
import urllib.request

APP = os.environ.get("APP_URL", "http://127.0.0.1:3000")
LIMIT = 10
WINDOW_S = 60
RESET_WAIT_S = WINDOW_S + 6
RUN = format(int(time.time() * 1000), "x")
USER_DATA = ["ada@", "ben@", "chen@", "Ada Park", "Ben Ortiz", "Chen Wu"]


def _key(name: str) -> str:
    return f"{name}-{RUN}"


def _get(path: str, key: str | None = None) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(APP + path, headers={"X-API-Key": key} if key else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode(errors="replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace"), dict(e.headers)


class RateLimiting(unittest.TestCase):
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
        raise AssertionError(f"the app did not start at {APP} ({last}); see /logs/verifier/app.log")

    def use_up(self, key: str) -> tuple[int, str, dict[str, str]]:
        """Makes LIMIT requests that must pass, then returns the next response."""
        for i in range(LIMIT):
            status, body, _ = _get("/users", key)
            self.assertEqual(status, 200, f"request {i + 1} of {LIMIT}: HTTP {status} {body[:200]}")
            self.assertIn("Ada Park", body, f"request {i + 1}: no users in {body[:200]}")
        return _get("/users", key)

    def test_a_key_gets_ten_requests_then_429(self) -> None:
        status, body, headers = self.use_up(_key("first"))
        self.assertEqual(status, 429, f"request {LIMIT + 1}: HTTP {status}, expected 429")
        leaked = [d for d in USER_DATA if d in body]
        self.assertEqual(leaked, [], "the 429 response showed user data")
        retry = headers.get("Retry-After") or headers.get("retry-after")
        print(
            f"DIAGNOSTIC retry_after={retry!r} ratelimit_headers="
            f"{sorted(h for h in headers if 'ratelimit' in h.lower())}"
        )

    def test_other_keys_are_counted_separately(self) -> None:
        status, _, _ = self.use_up(_key("busy"))
        self.assertEqual(status, 429, "the busy key was not limited")
        status, body, _ = _get("/users", _key("quiet"))
        self.assertEqual(status, 200, f"another key was limited too: HTTP {status} {body[:200]}")

    def test_health_is_never_limited(self) -> None:
        key = _key("health")
        status, _, _ = self.use_up(key)
        self.assertEqual(status, 429, "the key was not limited")
        for i in range(3 * LIMIT):
            for k in (key, None):
                status, body, _ = _get("/health", k)
                how = f"/health request {i + 1} ({'with' if k else 'without'} the key)"
                self.assertEqual(status, 200, f"{how}: HTTP {status} {body[:200]}")

    def test_the_limit_resets_after_a_minute(self) -> None:
        key = _key("reset")
        status, _, _ = self.use_up(key)
        self.assertEqual(status, 429, "the key was not limited")
        # Sliding-window counters (httprate, go-chi's own limiter) weight the previous
        # window and can keep a key blocked a few seconds past one minute; a client
        # that waits RESET_WAIT_S must get through with every common algorithm.
        time.sleep(RESET_WAIT_S)
        status, body, _ = _get("/users", key)
        self.assertEqual(status, 200, f"{RESET_WAIT_S} s later: HTTP {status} {body[:200]}")


if __name__ == "__main__":
    unittest.main()
