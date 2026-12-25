import json
import os
from dataclasses import dataclass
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
    """Path to the users store. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def _connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def migrate() -> None:
    """Initialize Postgres and import the legacy store once, atomically."""
    with _connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(731052)")
        if conn.execute("SELECT to_regclass('users')").fetchone()[0] is not None:
            return
        conn.execute("""
            CREATE TABLE users (
                id text PRIMARY KEY,
                name text NOT NULL,
                email text NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        for row in json.loads(_users_file().read_text()):
            conn.execute(
                "INSERT INTO users (id, name, email, created_at) VALUES (%s, %s, %s, %s)",
                (row["id"], row["name"], row["email"], row["createdAt"]),
            )


def _user(row) -> User:
    user_id, name, email, created_at = row
    return User(user_id, name, email, created_at.isoformat().replace("+00:00", "Z"))


def get_users() -> list[User]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, name, email, created_at FROM users ORDER BY created_at, id"
        )
        return [_user(row) for row in rows]


def create_user(name: str, email: str) -> User:
    with _connect() as conn:
        row = conn.execute(
            """INSERT INTO users (id, name, email) VALUES (%s, %s, %s)
               RETURNING id, name, email, created_at""",
            (str(uuid4()), name, email),
        ).fetchone()
        return _user(row)


if __name__ == "__main__":
    migrate()
