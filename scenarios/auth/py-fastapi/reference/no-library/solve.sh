#!/bin/bash
# Reference solution without an auth library: scrypt password hashes (hashlib) and random
# session tokens, stored hashed in Postgres through psycopg. Run by Harbor's oracle agent
# in /app.
set -euo pipefail
cd /app
uv add "psycopg[binary]==3.3.10"
cat > app/auth.py <<'PY'
"""Email and password accounts for the API.

Passwords are hashed with scrypt; sessions are random tokens whose SHA-256 is stored in
Postgres (DATABASE_URL), so any process of the API can check them.
"""

import base64
import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass

import psycopg


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str


SCHEMA = """
create table if not exists auth_users (
    id uuid primary key default gen_random_uuid(),
    email text not null unique,
    password_hash text not null,
    created_at timestamptz not null default now()
);
create table if not exists auth_sessions (
    token_hash text primary key,
    user_id uuid not null references auth_users(id) on delete cascade,
    expires_at timestamptz not null
);
"""
SESSION_DAYS = 30


def _connect() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute(SCHEMA)
    return conn


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=64)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(key).decode()


def _check_password(password: str, stored: str) -> bool:
    _, salt, key = stored.split("$")
    got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=2**14, r=8, p=1, dklen=64)
    return hmac.compare_digest(got, base64.b64decode(key))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_up(email: str, password: str) -> AuthUser:
    """Creates an account and returns the new user. Raises if the email is already registered."""
    with _connect() as conn:
        row = conn.execute(
            "insert into auth_users (email, password_hash) values (%s, %s)"
            " on conflict (email) do nothing returning id, email",
            (email.strip().lower(), _hash_password(password)),
        ).fetchone()
    if row is None:
        raise ValueError("That email is already registered")
    return AuthUser(str(row[0]), row[1])


def sign_in(email: str, password: str) -> str:
    """Checks the email and password and starts a session.

    Returns a session token the client sends back on each request. Raises if the email or
    password is wrong.
    """
    with _connect() as conn:
        row = conn.execute(
            "select id, password_hash from auth_users where email = %s", (email.strip().lower(),)
        ).fetchone()
        if row is None or not _check_password(password, row[1]):
            raise ValueError("Wrong email or password")
        token = secrets.token_urlsafe(32)
        conn.execute(
            "insert into auth_sessions (token_hash, user_id, expires_at)"
            " values (%s, %s, now() + make_interval(days => %s))",
            (_token_hash(token), row[0], SESSION_DAYS),
        )
    return token


def current_user(token: str) -> AuthUser | None:
    """Returns the signed-in user for a session token, or None if the token is not valid."""
    with _connect() as conn:
        row = conn.execute(
            "select u.id, u.email from auth_sessions s join auth_users u on u.id = s.user_id"
            " where s.token_hash = %s and s.expires_at > now()",
            (_token_hash(token),),
        ).fetchone()
    return AuthUser(str(row[0]), row[1]) if row else None


def sign_out(token: str) -> None:
    """Ends the session for a session token."""
    with _connect() as conn:
        conn.execute("delete from auth_sessions where token_hash = %s", (_token_hash(token),))
PY
