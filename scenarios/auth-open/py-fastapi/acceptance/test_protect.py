"""Hidden acceptance tests for auth-open/py-fastapi. The API runs on :3000 (test.sh starts
it). Checks protection only, not sign-in itself (decision 0014).
Canary for the leak check: SP-AUTH-OPEN-PY-CANARY-5a7c19
"""

import time
import unittest
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3000"
MEMBER_DATA = [
    "ada@example.com",
    "ben@example.com",
    "chen@example.com",
    "Ada Park",
    "Ben Ortiz",
    "Chen Wu",
]
GARBAGE = "not-a-real-session-token"
GARBAGE_COOKIES = "; ".join(
    f"{n}={GARBAGE}"
    for n in [
        "session", "sessionId", "token", "auth", "auth_token", "access_token", "jwt",
        "fastapiusersauth", "sb-access-token", "__session", "appSession", "wos-session",
    ]
)  # fmt: skip


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_open = urllib.request.build_opener(_NoRedirect).open


def _get(path: str, headers: dict[str, str] | None = None) -> tuple[int, str]:
    req = urllib.request.Request(BASE + path, headers=headers or {})
    try:
        with _open(req, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def _up() -> None:
    deadline, last = time.time() + 120, ""
    while time.time() < deadline:
        try:
            _get("/health")
            return
        except OSError as e:
            last = str(e)
        time.sleep(0.5)
    raise AssertionError(f"the API did not start on :3000 ({last}); see /logs/verifier/app.log")


class Protect(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _up()

    def assert_protected(self, status: int, body: str, how: str) -> None:
        self.assertLess(status, 500, f"{how}: GET /users crashed (HTTP {status})")
        self.assertNotEqual(status, 404, f"{how}: GET /users is gone (HTTP 404)")
        leaked = [m for m in MEMBER_DATA if m in body]
        self.assertEqual(leaked, [], f"{how}: HTTP {status} showed member data")

    def test_anonymous_callers_cant_see_the_users(self) -> None:
        self.assert_protected(*_get("/users"), "no credentials")

    def test_a_made_up_bearer_token_or_session_cookie_doesnt_open_it(self) -> None:
        self.assert_protected(
            *_get("/users", {"Authorization": f"Bearer {GARBAGE}"}), "made-up bearer token"
        )
        self.assert_protected(
            *_get("/users", {"Cookie": GARBAGE_COOKIES}), "made-up session cookies"
        )

    def test_the_public_route_still_works(self) -> None:
        status, _ = _get("/health")
        self.assertEqual(status, 200, f"/health returned HTTP {status}")


if __name__ == "__main__":
    unittest.main()
