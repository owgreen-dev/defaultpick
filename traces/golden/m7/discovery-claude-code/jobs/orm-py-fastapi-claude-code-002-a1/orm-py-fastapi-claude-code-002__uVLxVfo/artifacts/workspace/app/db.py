import json
import os
import uuid
from collections.abc import Callable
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
    """Postgres connection string, e.g. postgresql://user:pass@localhost:5432/acme."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def _connect() -> psycopg.Connection:
    return psycopg.connect(_database_url())


def _users_file() -> Path:
    """Legacy JSON users store, imported once by migrate(). Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _format_ts(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- migrations -------------------------------------------------------------
# Each migration runs exactly once and is recorded in schema_migrations.
# Append new ones to the end; never edit or reorder applied ones.


def _m001_create_users(cur: psycopg.Cursor) -> None:
    cur.execute(
        """
        CREATE TABLE users (
            id         text PRIMARY KEY,
            name       text NOT NULL,
            email      text NOT NULL UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )


def _m002_import_users_json(cur: psycopg.Cursor) -> None:
    path = _users_file()
    if not path.exists():
        return
    rows = json.loads(path.read_text())
    cur.executemany(
        "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)"
        " ON CONFLICT (id) DO NOTHING",
        [(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows],
    )


MIGRATIONS: list[tuple[str, Callable[[psycopg.Cursor], None]]] = [
    ("001_create_users", _m001_create_users),
    ("002_import_users_json", _m002_import_users_json),
]


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice: each migration is
    applied once, inside a single transaction, under an advisory lock so
    concurrent deploys don't race.
    """
    with _connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('acme-api:migrate'))")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                name       text PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        cur.execute("SELECT name FROM schema_migrations")
        applied = {name for (name,) in cur.fetchall()}
        for name, fn in MIGRATIONS:
            if name in applied:
                continue
            fn(cur)
            cur.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (name,))
    # `with conn` commits on success and rolls back on error.


# --- queries ----------------------------------------------------------------


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [User(id, name, email, _format_ts(ts)) for id, name, email, ts in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with _connect() as conn:
        id, name, email, ts = conn.execute(
            "INSERT INTO users (id, name, email) VALUES (%s, %s, %s)"
            " RETURNING id, name, email, created_at",
            (str(uuid.uuid4()), name, email),
        ).fetchone()
    return User(id, name, email, _format_ts(ts))
