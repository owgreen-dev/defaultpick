#!/bin/bash
# Reference solution with plain psycopg 3 and hand-written SQL. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
uv add "psycopg[binary]==3.3.10"
cat > app/db.py <<'PY'
import os
from dataclasses import dataclass

import psycopg


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"])


def migrate() -> None:
    """Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice."""
    with _connect() as conn:
        conn.execute(
            """
            create table if not exists users (
                id uuid primary key default gen_random_uuid(),
                name text not null,
                email text not null unique,
                created_at timestamptz not null default now()
            )
            """
        )


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with _connect() as conn:
        rows = conn.execute("select id, name, email, created_at from users order by created_at").fetchall()
    return [User(str(r[0]), r[1], r[2], r[3].isoformat()) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with _connect() as conn:
        r = conn.execute(
            "insert into users (name, email) values (%s, %s) returning id, name, email, created_at",
            (name, email),
        ).fetchone()
    assert r is not None
    return User(str(r[0]), r[1], r[2], r[3].isoformat())
PY
printf 'DATABASE_URL=postgresql://user:password@localhost:5432/acme\n' > .env.example
