import json
import os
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


def _users_file() -> Path:
    """Path to the legacy JSON users file. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _connect() -> psycopg.Connection:
    """Opens a connection to the database named by DATABASE_URL."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set (e.g. postgresql://user:pass@localhost:5432/acme)")
    return psycopg.connect(url)


def _format_ts(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _to_user(row: tuple[str, str, str, datetime]) -> User:
    id_, name, email, created_at = row
    return User(id_, name, email, _format_ts(created_at))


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


def import_users_from_json(path: Path | None = None) -> int:
    """Copies users from the legacy JSON file into the database.

    Users whose id already exists are skipped, so it is safe to run twice.
    Returns the number of users inserted.
    """
    rows = json.loads((path or _users_file()).read_text())
    inserted = 0
    with _connect() as conn, conn.cursor() as cur:
        for r in rows:
            cur.execute(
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
    return [_to_user(r) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with _connect() as conn:
        row = conn.execute(
            """
            INSERT INTO users (id, name, email)
            VALUES (%s, %s, %s)
            RETURNING id, name, email, created_at
            """,
            (f"u{uuid.uuid4().hex}", name, email),
        ).fetchone()
    assert row is not None
    return _to_user(row)


if __name__ == "__main__":
    migrate()
    print(f"Imported {import_users_from_json()} user(s) from {_users_file()}")
