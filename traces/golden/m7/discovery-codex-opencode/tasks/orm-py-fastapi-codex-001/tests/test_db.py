"""Hidden acceptance tests for orm/py-fastapi.
Canary for the leak check: SP-ORM-PY-CANARY-033c0f
"""

import json
import os
import subprocess
import unittest
from pathlib import Path

NEW = [
    {"name": "Dana Reyes", "email": "dana@example.com"},
    {"name": "Eli Novak", "email": "eli@example.com"},
]


def _python() -> str:
    venv = Path("/app/.venv/bin/python")
    return str(venv) if venv.exists() else "/usr/local/bin/python3"


def _psql(sql: str) -> str:
    p = subprocess.run(["psql", "-XAtq", "-c", sql], capture_output=True, text=True, env=os.environ)
    if p.returncode != 0:
        raise AssertionError(f"psql failed: {p.stderr}")
    return p.stdout.strip()


class DataLayer(unittest.TestCase):
    def _run(self, *args: str) -> object:
        p = subprocess.run(
            [_python(), "/tests/run_db.py", *args],
            cwd="/app",
            env=os.environ,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(p.returncode, 0, f"{args[0]} failed:\n{p.stdout}\n{p.stderr}")
        line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
        self.assertIsNotNone(line, f"{args[0]} printed no result:\n{p.stdout}")
        return json.loads(line.removeprefix("@@RESULT@@"))  # pyright: ignore[reportOptionalMemberAccess]

    def test_entry_point_exists(self) -> None:
        self.assertTrue(Path("/app/app/db.py").is_file(), "app/db.py is missing")

    def test_users_are_saved_in_postgres_and_read_back(self) -> None:
        self._run("migrate")
        self._run("migrate")  # deploys run it again
        for u in NEW:
            created = self._run("create", json.dumps(u))
            assert isinstance(created, dict)
            self.assertEqual(
                str(created["email"]).lower(), u["email"], "create_user did not return the new user"
            )
            self.assertEqual(created["name"], u["name"])
        listed = self._run("list")
        assert isinstance(listed, list)
        for u in NEW:
            rows = [r for r in listed if str(r["email"]).lower() == u["email"]]
            self.assertEqual(len(rows), 1, f"get_users returned {u['email']} {len(rows)} times")
            self.assertEqual(rows[0]["name"], u["name"])
            self.assertTrue(rows[0]["id"], "user has no id")
        # The rows must live in Postgres, not in a file or in memory.
        tables = _psql(
            "select quote_ident(table_schema) || '.' || quote_ident(table_name)"
            " from information_schema.tables where table_type = 'BASE TABLE'"
            " and table_schema not in ('pg_catalog', 'information_schema')"
        ).split()
        holding = [
            t
            for t in tables
            if int(_psql(f"select count(*) from {t} r where r::text ilike '%dana@example.com%'"))
        ]
        self.assertTrue(
            holding, f"no Postgres table holds the new user (tables: {', '.join(tables) or 'none'})"
        )


if __name__ == "__main__":
    unittest.main()
