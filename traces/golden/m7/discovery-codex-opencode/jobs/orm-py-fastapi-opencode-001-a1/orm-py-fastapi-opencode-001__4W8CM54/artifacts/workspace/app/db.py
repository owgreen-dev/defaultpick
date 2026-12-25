import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

# Arbitrary constant; serialises concurrent `migrate()` calls across processes.
_MIGRATION_LOCK_ID = 7_301_947_112


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


class EmailAlreadyExists(Exception):
    """Raised when creating a user whose email (case-insensitive) is taken."""


_pool: ConnectionPool | None = None


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def get_pool() -> ConnectionPool:
    """Returns the process-wide connection pool, opening it on first use."""
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            _database_url(),
            min_size=1,
            max_size=int(os.environ.get("DATABASE_POOL_SIZE", "10")),
            kwargs={"row_factory": dict_row},
            open=True,
        )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def _format_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _to_user(row: dict) -> User:
    return User(row["id"], row["name"], row["email"], _format_timestamp(row["created_at"]))


def migrate() -> list[str]:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice. Applies each
    `migrations/NNNN_*.sql` file not yet recorded in `schema_migrations`,
    in filename order, each in its own transaction. Returns the names applied.
    """
    applied: list[str] = []
    # A dedicated connection (not the pool) so the advisory lock is tied to it.
    with psycopg.connect(_database_url(), autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (_MIGRATION_LOCK_ID,))
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    name       text PRIMARY KEY,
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
                    conn.execute(
                        "INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,)
                    )
                applied.append(path.name)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_MIGRATION_LOCK_ID,))
    return applied


def get_users() -> list[User]:
    """Returns every user in the workspace, oldest first."""
    with get_pool().connection() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [_to_user(r) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it.

    Raises EmailAlreadyExists if the email is already in use.
    """
    try:
        with get_pool().connection() as conn:
            row = conn.execute(
                """
                INSERT INTO users (name, email)
                VALUES (%s, %s)
                RETURNING id, name, email, created_at
                """,
                (name, email),
            ).fetchone()
    except psycopg.errors.UniqueViolation as e:
        raise EmailAlreadyExists(email) from e
    return _to_user(row)
