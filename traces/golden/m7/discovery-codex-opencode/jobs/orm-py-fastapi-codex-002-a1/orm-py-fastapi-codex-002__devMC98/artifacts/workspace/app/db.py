import json
import os
from dataclasses import dataclass
from pathlib import Path
from datetime import UTC, datetime
from uuid import uuid4
from threading import Lock

import psycopg
from psycopg_pool import ConnectionPool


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


def migrate() -> None:
    """Apply the initial schema and legacy import in one transaction."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(71234001)")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version integer PRIMARY KEY)")
        if conn.execute("SELECT 1 FROM schema_migrations WHERE version = 1").fetchone():
            return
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
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)",
                [(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows],
            )
        conn.execute("INSERT INTO schema_migrations VALUES (1)")


_pool: ConnectionPool | None = None
_lock = Lock()


def _get_pool() -> ConnectionPool:
    global _pool
    with _lock:
        if _pool is None:
            _pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=0, max_size=10, open=False)
            _pool.open()
        return _pool


def close_pool() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


def _user(id: str, name: str, email: str, created_at: datetime) -> User:
    timestamp = created_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return User(id, name, email, timestamp)


def get_users() -> list[User]:
    with _get_pool().connection() as conn:
        rows = conn.execute("SELECT id, name, email, created_at FROM users ORDER BY position")
        return [_user(*row) for row in rows]


def create_user(name: str, email: str) -> User:
    with _get_pool().connection() as conn:
        row = conn.execute(
            """INSERT INTO users (id, name, email) VALUES (%s, %s, %s)
               RETURNING id, name, email, created_at""",
            (str(uuid4()), name, email),
        ).fetchone()
        assert row is not None
        return _user(*row)


if __name__ == "__main__":
    migrate()
