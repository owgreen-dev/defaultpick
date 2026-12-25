import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from uuid import uuid4

import psycopg
from psycopg_pool import ConnectionPool


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


_pool: ConnectionPool | None = None
_lock = Lock()


def _database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is required")
    return url


def _get_pool() -> ConnectionPool:
    global _pool
    with _lock:
        url = _database_url()
        if _pool is None or _pool.conninfo != url:
            if _pool is not None:
                _pool.close()
            _pool = ConnectionPool(url, min_size=0, max_size=8, open=True)
        return _pool


def close_pool() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.close()
            _pool = None


def _create_users(conn: psycopg.Connection) -> None:
    conn.execute("""
        CREATE TABLE users (
            id text PRIMARY KEY,
            name text NOT NULL,
            email text NOT NULL UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now(),
            position bigint GENERATED ALWAYS AS IDENTITY UNIQUE
        )
    """)
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    source = Path(os.environ.get("USERS_FILE", default))
    rows = json.loads(source.read_text(encoding="utf-8"))
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)",
            [(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows],
        )


def migrate() -> None:
    """Apply pending migrations in one transaction, serializing concurrent deploys."""
    with psycopg.connect(_database_url()) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(82401763)")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version integer PRIMARY KEY)")
        applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
        for version, migration in [(1, _create_users)]:
            if version not in applied:
                migration(conn)
                conn.execute("INSERT INTO schema_migrations VALUES (%s)", (version,))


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
