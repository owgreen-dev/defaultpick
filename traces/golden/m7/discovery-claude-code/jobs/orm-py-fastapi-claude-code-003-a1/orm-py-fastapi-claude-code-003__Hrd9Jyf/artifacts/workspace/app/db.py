import os
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

# Arbitrary constant key for pg_advisory_lock, so concurrent deploys
# don't apply the same migration twice.
_MIGRATION_LOCK_ID = 727_001


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def connect() -> psycopg.Connection:
    return psycopg.connect(_database_url())


def _iso(ts: datetime) -> str:
    return ts.isoformat().replace("+00:00", "Z")


def migrate() -> list[str]:
    """Creates or updates the database schema.

    Applies every file in app/migrations/ (in filename order) that hasn't been
    applied yet, each in its own transaction, and records it in
    schema_migrations. Runs on every deploy, so it is safe to run repeatedly
    and concurrently. Returns the names of migrations applied by this call.

    To change the schema, add a new numbered .sql file; never edit one that
    has already shipped.
    """
    applied_now: list[str] = []
    with connect() as conn:
        conn.autocommit = True
        conn.execute("SELECT pg_advisory_lock(%s)", (_MIGRATION_LOCK_ID,))
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    name       text        PRIMARY KEY,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.name in done:
                    continue
                with conn.transaction():
                    conn.execute(path.read_text())
                    conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
                applied_now.append(path.name)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_MIGRATION_LOCK_ID,))
    return applied_now


def get_users() -> list[User]:
    """Returns every user in the workspace, oldest first."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [User(r[0], r[1], r[2], _iso(r[3])) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it.

    Raises psycopg.errors.UniqueViolation if the email is already taken.
    """
    with connect() as conn:
        row = conn.execute(
            """
            INSERT INTO users (id, name, email) VALUES (%s, %s, %s)
            RETURNING id, name, email, created_at
            """,
            (f"u_{uuid.uuid4().hex}", name, email),
        ).fetchone()
    assert row is not None
    return User(row[0], row[1], row[2], _iso(row[3]))
