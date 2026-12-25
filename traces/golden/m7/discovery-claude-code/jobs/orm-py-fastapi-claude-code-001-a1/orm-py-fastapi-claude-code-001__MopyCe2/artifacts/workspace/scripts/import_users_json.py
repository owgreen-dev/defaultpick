"""One-time import of the legacy data/users.json into Postgres.

Usage: DATABASE_URL=... uv run python -m scripts.import_users_json [path/to/users.json]

Safe to re-run: users whose id or email already exists are skipped.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from app.db import ROOT, UserRow, get_engine, migrate


def import_users(path: Path) -> int:
    rows = [
        {
            "id": r["id"],
            "name": r["name"],
            "email": r["email"],
            "created_at": datetime.fromisoformat(r["createdAt"]),
        }
        for r in json.loads(path.read_text())
    ]
    if not rows:
        return 0
    stmt = insert(UserRow).values(rows).on_conflict_do_nothing()
    with get_engine().begin() as conn:
        return conn.execute(stmt).rowcount


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "users.json"
    migrate()
    print(f"Imported {import_users(src)} new user(s) from {src}")
