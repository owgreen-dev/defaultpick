import json
import os
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

import psycopg


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _users_file() -> Path:
    """Path to the users store. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"])


def migrate() -> None:
    """Apply schema and import the legacy file once, in one transaction."""
    with _connect() as conn:
        # Serialize concurrent deploys before creating any tables.
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('acme.users.migrate'))")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id text PRIMARY KEY,
                name text NOT NULL,
                email text NOT NULL,
                created_at timestamptz NOT NULL,
                position bigint GENERATED ALWAYS AS IDENTITY
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS acme_migrations (
                version text PRIMARY KEY
            )
        """)
        pending = conn.execute("""
            INSERT INTO acme_migrations VALUES ('001_import_users')
            ON CONFLICT DO NOTHING RETURNING version
        """).fetchone()
        if pending:
            rows = json.loads(_users_file().read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                raise ValueError("Expected a JSON array of users")
            with conn.cursor() as cursor:
                cursor.executemany(
                    """INSERT INTO users (id, name, email, created_at)
                       VALUES (%(id)s, %(name)s, %(email)s, %(createdAt)s)""",
                    rows,
                )


def _user(id: str, name: str, email: str, created_at: datetime) -> User:
    timestamp = created_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return User(id, name, email, timestamp)


def get_users() -> list[User]:
    """Return users in their original insertion order."""
    with _connect() as conn:
        rows = conn.execute("SELECT id, name, email, created_at FROM users ORDER BY position")
        return [_user(*row) for row in rows]


def create_user(name: str, email: str) -> User:
    with _connect() as conn:
        row = conn.execute(
            """INSERT INTO users (id, name, email, created_at)
               VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
               RETURNING id, name, email, created_at""",
            (str(uuid4()), name, email),
        ).fetchone()
        assert row is not None
        return _user(*row)


if __name__ == "__main__":
    migrate()
