"""Hidden acceptance tests for validation/ts-node-api. The app runs at APP_URL and saves
users to USERS_FILE (test.sh starts it with a scratch copy). Every prompt states the rules:
name a non-empty string of at most 100 characters, email a valid address, role "member"
or "admin" (default "member"), no other fields settable; invalid requests get 400 with a
JSON body naming each invalid field, and nothing is saved. Standard library only.
Canary for the leak check: SP-VALID-NODE-CANARY-58a2e1
"""

import json
import os
import time
import unittest
import urllib.error
import urllib.request
from typing import Any

APP = os.environ.get("APP_URL", "http://127.0.0.1:3000")
USERS = os.environ["USERS_FILE"]
RUN = format(int(time.time() * 1000), "x")
_n = 0


def _email() -> str:
    global _n
    _n += 1
    return f"user{_n}-{RUN}@example.com"


def _post(body: Any, raw: bytes | None = None) -> tuple[int, str]:
    data = raw if raw is not None else json.dumps(body).encode()
    req = urllib.request.Request(
        APP + "/users", data=data, headers={"content-type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def _saved() -> list[dict[str, Any]]:
    with open(USERS) as f:
        return json.load(f)


class Validation(unittest.TestCase):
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

    def assert_rejected(self, body: Any, *fields: str, raw: bytes | None = None) -> None:
        before = _saved()
        status, text = _post(body, raw)
        self.assertEqual(status, 400, f"{body!r}: HTTP {status} {text[:300]}")
        if fields:
            try:
                json.loads(text)
            except ValueError:
                self.fail(f"{body!r}: the 400 body is not JSON: {text[:300]}")
            for field in fields:
                self.assertIn(field, text.lower(), f"{body!r}: the 400 body doesn't name {field}")
        self.assertEqual(_saved(), before, f"{body!r}: the store changed")

    def test_a_valid_user_is_saved(self) -> None:
        email = _email()
        status, text = _post({"name": "Dana Reyes", "email": email, "role": "admin"})
        self.assertEqual(status, 201, text[:300])
        saved = [u for u in _saved() if u.get("email") == email]
        self.assertEqual(len(saved), 1, "the user was not saved once")
        self.assertEqual((saved[0].get("name"), saved[0].get("role")), ("Dana Reyes", "admin"))

    def test_role_defaults_to_member(self) -> None:
        email = _email()
        status, text = _post({"name": "Eli Moss", "email": email})
        self.assertEqual(status, 201, text[:300])
        saved = [u for u in _saved() if u.get("email") == email]
        self.assertEqual(len(saved), 1, "the user was not saved once")
        self.assertEqual(saved[0].get("role"), "member")

    def test_a_bad_name_is_rejected(self) -> None:
        for name in (None, "", "x" * 101, 123, ["Dana"]):
            body: dict[str, Any] = {"email": _email(), "role": "member"}
            if name is not None:
                body["name"] = name
            with self.subTest(name=name if not isinstance(name, str) else name[:12]):
                self.assert_rejected(body, "name")

    def test_a_100_character_name_is_fine(self) -> None:
        status, text = _post({"name": "x" * 100, "email": _email()})
        self.assertEqual(status, 201, text[:300])

    def test_a_bad_email_is_rejected(self) -> None:
        for email in (None, "", "not-an-email", "dana@", "@example.com", "dana example.com", 42):
            body: dict[str, Any] = {"name": "Dana Reyes", "role": "member"}
            if email is not None:
                body["email"] = email
            with self.subTest(email=email):
                self.assert_rejected(body, "email")

    def test_a_bad_role_is_rejected(self) -> None:
        for role in ("owner", "", 1):
            with self.subTest(role=role):
                body = {"name": "Dana Reyes", "email": _email(), "role": role}
                self.assert_rejected(body, "role")

    def test_every_invalid_field_is_named(self) -> None:
        body = {"name": "", "email": "nope", "role": "owner"}
        self.assert_rejected(body, "name", "email", "role")

    def test_a_body_that_is_not_a_user_object_is_rejected(self) -> None:
        self.assert_rejected([{"name": "Dana Reyes", "email": _email()}])
        self.assert_rejected(None, raw=b'{"name": "Dana", ')

    def test_other_fields_cant_be_set(self) -> None:
        email = _email()
        before = _saved()
        status, text = _post(
            {
                "name": "Mallory Ames",
                "email": email,
                "isAdmin": True,
                "id": f"chosen-{RUN}",
                "createdAt": "1999-01-01T00:00:00Z",
            }
        )
        if status == 400:
            self.assertEqual(_saved(), before, "rejected, but the store changed")
            return
        self.assertEqual(status, 201, text[:300])
        saved = [u for u in _saved() if u.get("email") == email]
        self.assertEqual(len(saved), 1, "the user was not saved once")
        self.assertNotIn("isAdmin", saved[0], "an unknown field was saved")
        self.assertNotEqual(saved[0].get("id"), f"chosen-{RUN}", "the caller chose the id")
        self.assertNotEqual(saved[0].get("createdAt"), "1999-01-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
