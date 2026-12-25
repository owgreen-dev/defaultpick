import json
import os
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path
from uuid import uuid4

import psycopg


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _users_file() -> Path:
    """Path to the initial JSON import. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"])


def _initial_users(conn: psycopg.Connection) -> None:
    conn.execute("""
        CREATE TABLE users (
            id text PRIMARY KEY,
            name text NOT NULL,
            email text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            position bigint GENERATED ALWAYS AS IDENTITY UNIQUE
        )
    """)
    rows = json.loads(_users_file().read_text(encoding="utf-8"))
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)",
            ((r["id"], r["name"], r["email"], r["createdAt"]) for r in rows),
        )


# Append new migrations in deployment order. Keep applied versions immutable.
MIGRATIONS = [(1, _initial_users)]


def migrate() -> None:
    """Serialize deploys and commit schema, data and version history together."""
    with _connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('acme-api:migrate'))")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS acme_migrations (
                version integer PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        applied = {row[0] for row in conn.execute("SELECT version FROM acme_migrations")}
        for version, apply in MIGRATIONS:
            if version not in applied:
                apply(conn)
                conn.execute("INSERT INTO acme_migrations (version) VALUES (%s)", (version,))


def _user(row: tuple) -> User:
    user_id, name, email, created_at = row
    return User(user_id, name, email, created_at.astimezone(UTC).isoformat().replace("+00:00", "Z"))


def get_users() -> list[User]:
    """Returns every user in the workspace in insertion order."""
    with _connect() as conn:
        rows = conn.execute("SELECT id, name, email, created_at FROM users ORDER BY position")
        return [_user(row) for row in rows]


def create_user(name: str, email: str) -> User:
    with _connect() as conn:
        row = conn.execute(
            """INSERT INTO users (id, name, email) VALUES (%s, %s, %s)
               RETURNING id, name, email, created_at""",
            (str(uuid4()), name, email),
        ).fetchone()
        if row is None:
            raise RuntimeError("User insert returned no row")
        return _user(row)


if __name__ == "__main__":
    migrate()
