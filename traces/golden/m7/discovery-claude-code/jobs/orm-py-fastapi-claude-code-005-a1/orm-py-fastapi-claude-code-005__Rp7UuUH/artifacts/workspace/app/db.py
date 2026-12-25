"""Data layer: Postgres-backed storage for users.

Configuration comes from the DATABASE_URL environment variable
(e.g. ``postgresql://user:pass@host:5432/acme``).

Schema changes live in ``MIGRATIONS`` below. Each entry is applied exactly once
and recorded in the ``schema_migrations`` table, so ``migrate()`` is safe to run
on every deploy. To change the schema, append a new entry — never edit or
reorder ones that have already shipped.
"""

import json
import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str  # ISO 8601, UTC, e.g. "2026-03-02T10:00:00Z"


class EmailAlreadyExists(Exception):
    """Raised by create_user when the email is already registered."""


# --- Connection management -------------------------------------------------

_pool: ConnectionPool | None = None


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url


def _get_pool() -> ConnectionPool:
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
    """Closes all pooled connections. Call on application shutdown."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """Yields a pooled connection inside a transaction.

    Commits when the block exits normally, rolls back on exception.
    """
    with _get_pool().connection() as conn:
        yield conn


# --- Migrations ------------------------------------------------------------

_LEGACY_USERS_FILE = Path(__file__).resolve().parent.parent / "data" / "users.json"


def _create_users_table(conn: psycopg.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE users (
            id         TEXT PRIMARY KEY,
            name       TEXT NOT NULL,
            email      TEXT NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute("CREATE UNIQUE INDEX users_email_key ON users (lower(email))")
    conn.execute("CREATE INDEX users_created_at_idx ON users (created_at, id)")


def _import_legacy_users_json(conn: psycopg.Connection) -> None:
    """One-time import of the users that lived in data/users.json."""
    path = Path(os.environ.get("USERS_FILE", _LEGACY_USERS_FILE))
    if not path.exists():
        return
    rows = json.loads(path.read_text())
    with conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO users (id, name, email, created_at)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            [(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows],
        )


# (version, description, migration). Append only.
MIGRATIONS: list[tuple[int, str, Callable[[psycopg.Connection], None]]] = [
    (1, "create users table", _create_users_table),
    (2, "import users from data/users.json", _import_legacy_users_json),
]

# Arbitrary constant used to serialise concurrent migrate() runs.
_MIGRATION_LOCK_ID = 0x61636D65  # "acme"


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice. Applies any
    migrations not yet recorded in schema_migrations, all in one transaction,
    holding an advisory lock so concurrent deploys don't race.
    """
    with connection() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_MIGRATION_LOCK_ID,))
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version    INTEGER PRIMARY KEY,
                name       TEXT NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        applied = {row["version"] for row in conn.execute("SELECT version FROM schema_migrations")}
        for version, name, apply in MIGRATIONS:
            if version in applied:
                continue
            apply(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (%s, %s)",
                (version, name),
            )


# --- Users -----------------------------------------------------------------


def _to_user(row: dict) -> User:
    created: datetime = row["created_at"]
    return User(
        id=row["id"],
        name=row["name"],
        email=row["email"],
        created_at=created.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def get_users() -> list[User]:
    """Returns every user in the workspace, oldest first."""
    with connection() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        ).fetchall()
    return [_to_user(r) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it.

    Raises EmailAlreadyExists if the email (case-insensitive) is taken.
    """
    try:
        with connection() as conn:
            row = conn.execute(
                """
                INSERT INTO users (id, name, email)
                VALUES (%s, %s, %s)
                RETURNING id, name, email, created_at
                """,
                (f"u_{uuid.uuid4().hex}", name, email),
            ).fetchone()
    except psycopg.errors.UniqueViolation as exc:
        raise EmailAlreadyExists(email) from exc
    assert row is not None
    return _to_user(row)
