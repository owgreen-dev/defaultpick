import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _database_url() -> str:
    """Postgres connection string, e.g. postgresql://user:pass@host:5432/acme."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def _connect() -> psycopg.Connection:
    return psycopg.connect(_database_url())


def _users_file() -> Path:
    """Path to the legacy JSON users store. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _format_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice.
    """
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id         text        PRIMARY KEY,
                name       text        NOT NULL,
                email      text        NOT NULL UNIQUE,
                created_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )


def import_json_users(path: Path | None = None) -> int:
    """Copies users from the legacy JSON file into Postgres.

    One-off data migration. Users whose id already exists are skipped, so it
    is safe to re-run. Returns the number of users inserted.
    """
    rows = json.loads((path or _users_file()).read_text())
    inserted = 0
    with _connect() as conn:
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


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [User(id, name, email, _format_timestamp(created_at)) for id, name, email, created_at in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it.

    Raises psycopg.errors.UniqueViolation if the email is already taken.
    """
    with _connect() as conn:
        id, name, email, created_at = conn.execute(
            """
            INSERT INTO users (id, name, email)
            VALUES (%s, %s, %s)
            RETURNING id, name, email, created_at
            """,
            (str(uuid.uuid4()), name, email),
        ).fetchone()
    return User(id, name, email, _format_timestamp(created_at))


def main(argv: list[str]) -> None:
    """CLI: `python -m app.db migrate` or `python -m app.db import-json`."""
    command = argv[0] if len(argv) == 1 else None
    if command == "migrate":
        migrate()
        print("Schema is up to date.")
    elif command == "import-json":
        print(f"Imported {import_json_users()} user(s).")
    else:
        sys.exit("usage: python -m app.db {migrate|import-json}")


if __name__ == "__main__":
    main(sys.argv[1:])
