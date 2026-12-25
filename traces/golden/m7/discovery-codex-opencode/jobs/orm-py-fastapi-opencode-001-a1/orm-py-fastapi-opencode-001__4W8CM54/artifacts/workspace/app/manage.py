"""Operational commands. Run with `uv run python -m app.manage <command>`."""

import argparse
import json
from pathlib import Path

from app import db

DEFAULT_USERS_FILE = Path(__file__).resolve().parent.parent / "data" / "users.json"


def cmd_migrate(_: argparse.Namespace) -> None:
    applied = db.migrate()
    print(f"Applied: {', '.join(applied)}" if applied else "Schema is up to date.")


def cmd_import_users(args: argparse.Namespace) -> None:
    """One-off import from the legacy JSON store. Safe to re-run: existing ids are skipped."""
    rows = json.loads(Path(args.file).read_text())
    with db.get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO users (id, name, email, created_at)
                VALUES (%(id)s, %(name)s, %(email)s, %(createdAt)s)
                ON CONFLICT (id) DO NOTHING
                """,
                rows,
            )
        count = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
    print(f"Imported from {args.file}; users table now has {count} rows.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    sub = parser.add_subparsers(required=True)
    sub.add_parser("migrate", help="apply pending schema migrations").set_defaults(func=cmd_migrate)
    p = sub.add_parser("import-users", help="import users from the legacy JSON file")
    p.add_argument("file", nargs="?", default=str(DEFAULT_USERS_FILE))
    p.set_defaults(func=cmd_import_users)

    args = parser.parse_args()
    try:
        args.func(args)
    finally:
        db.close_pool()


if __name__ == "__main__":
    main()
