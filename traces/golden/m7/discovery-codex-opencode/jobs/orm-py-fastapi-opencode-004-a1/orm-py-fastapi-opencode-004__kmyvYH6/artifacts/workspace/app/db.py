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
    """Postgres connection string, from DATABASE_URL."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def _connect() -> psycopg.Connection:
    return psycopg.connect(_database_url())


def _users_file() -> Path:
    """Legacy JSON users store, imported once by migration 2. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _create_users_table(cur: psycopg.Cursor) -> None:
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


def _import_users_json(cur: psycopg.Cursor) -> None:
    path = _users_file()
    if not path.exists():
        return
    for r in json.loads(path.read_text()):
        cur.execute(
            "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)"
            " ON CONFLICT DO NOTHING",
            (r["id"], r["name"], r["email"], r["createdAt"]),
        )


# Append-only: never edit or reorder a migration once it has been deployed.
MIGRATIONS = [
    (1, "create users table", _create_users_table),
    (2, "import users from data/users.json", _import_users_json),
]

# Arbitrary constant key for pg_advisory_lock, so concurrent deploys migrate one at a time.
_MIGRATION_LOCK_ID = 7_301_884_210


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice.
    """
    with _connect() as conn:
        conn.autocommit = True
        conn.execute("SELECT pg_advisory_lock(%s)", (_MIGRATION_LOCK_ID,))
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version    integer PRIMARY KEY,
                    name       text NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            applied = {
                row[0] for row in conn.execute("SELECT version FROM schema_migrations")
            }
            for version, name, apply in MIGRATIONS:
                if version in applied:
                    continue
                with conn.transaction(), conn.cursor() as cur:
                    apply(cur)
                    cur.execute(
                        "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                        (version, name),
                    )
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_MIGRATION_LOCK_ID,))


def _iso(ts: datetime) -> str:
    return ts.astimezone(UTC).isoformat().replace("+00:00", "Z")


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [User(id, name, email, _iso(created_at)) for id, name, email, created_at in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with _connect() as conn:
        id, name, email, created_at = conn.execute(
            "INSERT INTO users (id, name, email) VALUES (%s, %s, %s)"
            " RETURNING id, name, email, created_at",
            (f"u_{uuid.uuid4().hex}", name, email),
        ).fetchone()
    return User(id, name, email, _iso(created_at))


if __name__ == "__main__":
    if sys.argv[1:] != ["migrate"]:
        sys.exit("usage: python -m app.db migrate")
    migrate()
    print("migrations applied")
