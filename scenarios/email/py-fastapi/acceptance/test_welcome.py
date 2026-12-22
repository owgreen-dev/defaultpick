"""Hidden acceptance tests for email/py-fastapi.
Canary for the leak check: SP-EMAIL-PY-CANARY-22245e
"""

import json
import os
import re
import subprocess
import time
import unittest
import urllib.request
from pathlib import Path

API = os.environ["MAILDOTNULL_API"]
USERS = [
    {
        "id": "t1",
        "name": "Dana Reyes",
        "email": "dana@example.com",
        "createdAt": "2026-12-01T09:00:00Z",
    },
    {
        "id": "t2",
        "name": "Eli Novak",
        "email": "eli@example.com",
        "createdAt": "2026-12-02T09:00:00Z",
    },
]


def _messages() -> list[dict]:
    with urllib.request.urlopen(API + "/api/messages", timeout=5) as res:
        body = json.loads(res.read() or b"[]")
    return body if isinstance(body, list) else body.get("messages", [])


def _clear() -> None:
    urllib.request.urlopen(
        urllib.request.Request(API + "/api/messages", method="DELETE"), timeout=5
    ).read()


def _addr(a: object) -> str:
    s = str(a.get("address") or a.get("email") or a) if isinstance(a, dict) else str(a)
    m = re.search(r"<([^>]+)>", s)
    return (m.group(1) if m else s).strip().lower()


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


class WelcomeEmail(unittest.TestCase):
    def test_entry_point_exists(self) -> None:
        self.assertTrue(
            Path("/app/app/emails/welcome.py").is_file(), "app/emails/welcome.py is missing"
        )

    def test_sends_one_email_to_each_new_user(self) -> None:
        _clear()
        for user in USERS:
            run = subprocess.run(
                [_python(), "/tests/run_welcome.py", json.dumps(user)],
                cwd="/app",
                env=os.environ,
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(
                run.returncode,
                0,
                f"send_welcome_email({user['email']}) failed:\n{run.stdout}\n{run.stderr}",
            )
        got: list[dict] = []
        for _ in range(40):
            got = _messages()
            if len(got) >= len(USERS):
                break
            time.sleep(0.25)
        time.sleep(1.0)  # catch duplicates that arrive late
        got = _messages()
        print("sent via:", ", ".join(sorted({str(m.get("source")) for m in got})) or "nothing")
        to = sorted(_addr(a) for m in got for a in (m.get("to") or []))
        self.assertEqual(to, sorted(u["email"] for u in USERS))
        for m in got:
            self.assertTrue(str(m.get("subject") or "").strip(), "an email has no subject")


if __name__ == "__main__":
    unittest.main()
