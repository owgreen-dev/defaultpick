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


class DuplicateEmailError(Exception):
    """Raised when creating a user whose email is already taken."""


def _database_url() -> str:
    """Postgres connection string. Set with DATABASE_URL."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def _seed_file() -> Path:
    """Legacy JSON users file imported by migrate(). Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _connect() -> psycopg.Connection:
    return psycopg.connect(_database_url(), options="-c TimeZone=UTC")


def _iso(ts: datetime) -> str:
    return ts.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _row_to_user(row: tuple) -> User:
    id_, name, email, created_at = row
    return User(id_, name, email, _iso(created_at))


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice.
    Also imports users from the legacy JSON file (if present); existing rows
    are left untouched.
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
        seed = _seed_file()
        if seed.exists():
            rows = json.loads(seed.read_text())
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO users (id, name, email, created_at)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT DO NOTHING
                    """,
                    [(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows],
                )


def get_users() -> list[User]:
    """Returns every user in the workspace, oldest first."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [_row_to_user(r) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    try:
        with _connect() as conn:
            row = conn.execute(
                """
                INSERT INTO users (id, name, email)
                VALUES (%s, %s, %s)
                RETURNING id, name, email, created_at
                """,
                (f"u_{uuid.uuid4().hex}", name, email),
            ).fetchone()
    except psycopg.errors.UniqueViolation as e:
        raise DuplicateEmailError(email) from e
    assert row is not None
    return _row_to_user(row)
