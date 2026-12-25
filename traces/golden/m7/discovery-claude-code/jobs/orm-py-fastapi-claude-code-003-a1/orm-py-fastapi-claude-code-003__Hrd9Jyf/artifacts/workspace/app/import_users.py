"""One-off import of the legacy data/users.json into Postgres.

Usage: DATABASE_URL=... uv run python -m app.import_users [path/to/users.json]

Safe to re-run: users whose id already exists are skipped.
"""

import json
import sys
from pathlib import Path

from app.db import connect, migrate

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "data" / "users.json"


def import_users(path: Path) -> int:
    rows = json.loads(path.read_text())
    inserted = 0
    with connect() as conn:
        for r in rows:
            cur = conn.execute(
                """
                INSERT INTO users (id, name, email, created_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (r["id"], r["name"], r["email"], r["createdAt"]),
            )
            inserted += cur.rowcount
    return inserted


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    migrate()
    n = import_users(path)
    print(f"Imported {n} new user(s) from {path}")
