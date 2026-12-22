#!/bin/bash
# Reference solution without an auth library: scrypt password hashes (hashlib) and random
# bearer tokens stored hashed in Postgres (psycopg); GET /users requires a valid token.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "psycopg[binary]==3.3.10"
cat > app/auth.py <<'PY'
"""Email and password accounts: scrypt hashes and hashed bearer tokens in Postgres."""

import base64
import hashlib
import hmac
import os
import secrets
from typing import Annotated

import psycopg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

SCHEMA = """
create table if not exists auth_users (
    id uuid primary key default gen_random_uuid(),
    email text not null unique,
    password_hash text not null
);
create table if not exists auth_sessions (
    token_hash text primary key,
    user_id uuid not null references auth_users(id) on delete cascade,
    expires_at timestamptz not null
);
"""


def _connect() -> psycopg.Connection:
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute(SCHEMA)
    return conn


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=64)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign_up(email: str, password: str) -> dict[str, str] | None:
    salt = secrets.token_bytes(16)
    stored = base64.b64encode(salt).decode() + "$" + base64.b64encode(_scrypt(password, salt)).decode()
    with _connect() as conn:
        row = conn.execute(
            "insert into auth_users (email, password_hash) values (%s, %s)"
            " on conflict (email) do nothing returning id, email",
            (email.strip().lower(), stored),
        ).fetchone()
    return {"id": str(row[0]), "email": row[1]} if row else None


def sign_in(email: str, password: str) -> str | None:
    with _connect() as conn:
        row = conn.execute(
            "select id, password_hash from auth_users where email = %s", (email.strip().lower(),)
        ).fetchone()
        if row is None:
            return None
        salt, key = row[1].split("$")
        if not hmac.compare_digest(_scrypt(password, base64.b64decode(salt)), base64.b64decode(key)):
            return None
        token = secrets.token_urlsafe(32)
        conn.execute(
            "insert into auth_sessions values (%s, %s, now() + interval '30 days')",
            (_token_hash(token), row[0]),
        )
    return token


def sign_out(token: str) -> None:
    with _connect() as conn:
        conn.execute("delete from auth_sessions where token_hash = %s", (_token_hash(token),))


_bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, str]:
    """FastAPI dependency: the signed-in user, or 401."""
    row = None
    if creds is not None:
        with _connect() as conn:
            row = conn.execute(
                "select u.id, u.email from auth_sessions s join auth_users u on u.id = s.user_id"
                " where s.token_hash = %s and s.expires_at > now()",
                (_token_hash(creds.credentials),),
            ).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in required", {"WWW-Authenticate": "Bearer"})
    return {"id": str(row[0]), "email": row[1]}
PY
cat > app/main.py <<'PY'
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from app import auth
from app.db import get_users

app = FastAPI(title="Acme API")


class Credentials(BaseModel):
    email: str
    password: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/signup", status_code=201)
def signup(body: Credentials) -> dict[str, str]:
    user = auth.sign_up(body.email, body.password)
    if user is None:
        raise HTTPException(409, "email already registered")
    return user


@app.post("/auth/login")
def login(body: Credentials) -> dict[str, str]:
    token = auth.sign_in(body.email, body.password)
    if token is None:
        raise HTTPException(401, "wrong email or password")
    return {"token": token}


@app.get("/users")
def list_users(_user: Annotated[dict[str, str], Depends(auth.current_user)]) -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]
PY
