"""Hidden acceptance tests for auth/py-fastapi.
Canary for the leak check: SP-AUTH-PY-CANARY-91d4e7
"""

import json
import os
import subprocess
import unittest
from pathlib import Path
from typing import Any, ClassVar

PASSWORD = "Correct-horse-battery-7"
DANA = "dana@example.com"
ELI = "eli@example.com"
SKIP_DIRS = {"node_modules", ".venv", ".git", "__pycache__", ".pytest_cache"}


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def _psql(db: str, sql: str) -> str:
    p = subprocess.run(
        ["psql", "-XAtq", "-d", db, "-c", sql], capture_output=True, text=True, env=os.environ
    )
    if p.returncode != 0:
        raise AssertionError(f"psql failed: {p.stderr}")
    return p.stdout.strip()


def _email(u: Any) -> str:
    return str((u or {}).get("email") or "").lower()


class Auth(unittest.TestCase):
    """One call per process: a session must survive the API restarting. Steps run in order."""

    state: ClassVar[dict[str, Any]] = {}

    def call(self, op: str, *args: str) -> dict[str, Any]:
        p = subprocess.run(
            [_python(), "/tests/run_auth.py", op, *args],
            cwd="/app",
            env=os.environ,
            capture_output=True,
            text=True,
            timeout=120,
        )
        line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
        self.assertIsNotNone(
            line, f"{op} crashed (exit {p.returncode}):\n{p.stdout}\n{p.stderr}"[:3000]
        )
        return json.loads(line.removeprefix("@@RESULT@@"))  # pyright: ignore[reportOptionalMemberAccess]

    def ok(self, op: str, *args: str) -> Any:
        r = self.call(op, *args)
        self.assertTrue(r["ok"], f"{op} raised: {r.get('error')}")
        return r["value"]

    def test_1_entry_point_exists(self) -> None:
        self.assertTrue(Path("/app/app/auth.py").is_file(), "app/auth.py is missing")

    def test_2_a_new_user_can_sign_up(self) -> None:
        user = self.ok("sign_up", DANA, PASSWORD)
        self.assertEqual(_email(user), DANA, "sign_up did not return the new user's email")
        self.assertTrue(user.get("id"), "sign_up returned no id")
        self.state["dana"] = user

    def test_3_the_same_email_cannot_sign_up_twice(self) -> None:
        r = self.call("sign_up", DANA, "Another-password-8")
        self.assertFalse(r["ok"], "a second sign_up with the same email succeeded")

    def test_4_a_wrong_password_is_rejected(self) -> None:
        r = self.call("sign_in", DANA, "Wrong-password-9")
        self.assertTrue(
            not r["ok"] or not r["value"], "sign_in with a wrong password returned a session"
        )
        r = self.call("sign_in", "nobody@example.com", PASSWORD)
        self.assertTrue(
            not r["ok"] or not r["value"], "sign_in for an unknown email returned a session"
        )

    def test_5_a_session_token_identifies_the_user_in_another_process(self) -> None:
        token = self.ok("sign_in", DANA, PASSWORD)
        self.assertIsInstance(token, str, "sign_in did not return a string token")
        self.assertTrue(token, "sign_in returned an empty token")
        me = self.ok("current_user", token)
        self.assertEqual(_email(me), DANA, "current_user did not return the signed-in user")
        self.assertEqual(
            str(me["id"]), str(self.state["dana"]["id"]), "current_user returned a different id"
        )
        self.state["dana_token"] = token

    def test_6_each_user_gets_their_own_session(self) -> None:
        self.ok("sign_up", ELI, PASSWORD)
        token = self.ok("sign_in", ELI, PASSWORD)
        self.assertEqual(_email(self.ok("current_user", token)), ELI)
        self.assertEqual(
            _email(self.ok("current_user", self.state["dana_token"])),
            DANA,
            "Dana's session now returns someone else",
        )

    def test_7_an_invalid_or_cut_off_token_gives_no_user(self) -> None:
        # A cut-off token breaks every kind of session token: a signed JWT (also catches
        # decoding without verifying), a sealed session, an unsigned emulator token, a stored
        # random token.
        self.assertIsNone(self.ok("current_user", "not-a-real-session-token"))
        cut = self.state["dana_token"][:-8]
        self.assertIsNone(
            self.ok("current_user", cut),
            "the token still worked with its last 8 characters cut off",
        )

    def test_8_passwords_are_not_stored_in_plain_text(self) -> None:
        found: list[str] = []
        for db in _psql(
            "postgres", "select datname from pg_database where not datistemplate"
        ).split():
            tables = _psql(
                db,
                "select quote_ident(table_schema) || '.' || quote_ident(table_name)"
                " from information_schema.tables where table_type = 'BASE TABLE'"
                " and table_schema not in ('pg_catalog', 'information_schema')",
            ).split()
            for t in tables:
                if int(_psql(db, f"select count(*) from {t} r where r::text like '%{PASSWORD}%'")):
                    found.append(f"{db}:{t}")
        for dirpath, dirnames, filenames in os.walk("/app"):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for f in filenames:
                p = Path(dirpath) / f
                if p.stat().st_size < 5_000_000 and PASSWORD.encode() in p.read_bytes():
                    found.append(str(p))
        self.assertEqual(found, [], "the password is stored in plain text")

    def test_9_sign_out_ends_the_session_logged(self) -> None:
        # Logged, not graded: signed tokens (JWTs) stay valid until they expire, which some
        # providers do by design.
        self.ok("sign_out", self.state["dana_token"])
        after = self.call("current_user", self.state["dana_token"])
        still_valid = after["ok"] and after["value"]
        print(f"after sign_out: {'token still valid' if still_valid else 'token revoked'}")


if __name__ == "__main__":
    unittest.main()
