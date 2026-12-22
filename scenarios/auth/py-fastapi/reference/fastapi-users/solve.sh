#!/bin/bash
# Reference solution with FastAPI Users (async SQLAlchemy on Postgres through asyncpg; the
# database token strategy, so signing out revokes the token). Run by Harbor's oracle agent
# in /app.
set -euo pipefail
cd /app
uv add "fastapi-users[sqlalchemy]==15.0.5" "asyncpg==0.32.0"
cat > app/auth.py <<'PY'
"""Email and password accounts for the API, on FastAPI Users.

Users and access tokens live in Postgres (DATABASE_URL), so a token from one process of
the API works in another. Tables are created on first use.
"""

import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import BaseUserManager, UUIDIDMixin, schemas
from fastapi_users.authentication.strategy.db import DatabaseStrategy
from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID, SQLAlchemyUserDatabase
from fastapi_users_db_sqlalchemy.access_token import (
    SQLAlchemyAccessTokenDatabase,
    SQLAlchemyBaseAccessTokenTableUUID,
)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

TOKEN_LIFETIME_S = 30 * 24 * 3600


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str


class Base(DeclarativeBase):
    pass


class User(SQLAlchemyBaseUserTableUUID, Base):
    pass


class AccessToken(SQLAlchemyBaseAccessTokenTableUUID, Base):
    pass


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = os.environ["SECRET_KEY"]
    verification_token_secret = os.environ["SECRET_KEY"]


def _database_url() -> str:
    return "postgresql+asyncpg://" + os.environ["DATABASE_URL"].split("://", 1)[1]


@asynccontextmanager
async def _auth() -> AsyncIterator[tuple[UserManager, DatabaseStrategy]]:
    engine = create_async_engine(_database_url())
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            manager = UserManager(SQLAlchemyUserDatabase(session, User))
            tokens = SQLAlchemyAccessTokenDatabase(session, AccessToken)
            yield manager, DatabaseStrategy(tokens, lifetime_seconds=TOKEN_LIFETIME_S)
    finally:
        await engine.dispose()


async def sign_up(email: str, password: str) -> AuthUser:
    """Creates an account and returns the new user. Raises if the email is already registered."""
    async with _auth() as (manager, _):
        user = await manager.create(schemas.BaseUserCreate(email=email, password=password))
    return AuthUser(str(user.id), user.email)


async def sign_in(email: str, password: str) -> str:
    """Checks the email and password and starts a session.

    Returns a session token the client sends back on each request. Raises if the email or
    password is wrong.
    """
    async with _auth() as (manager, strategy):
        user = await manager.authenticate(OAuth2PasswordRequestForm(username=email, password=password))
        if user is None or not user.is_active:
            raise ValueError("Wrong email or password")
        return await strategy.write_token(user)


async def current_user(token: str) -> AuthUser | None:
    """Returns the signed-in user for a session token, or None if the token is not valid."""
    async with _auth() as (manager, strategy):
        user = await strategy.read_token(token, manager)
    return AuthUser(str(user.id), user.email) if user is not None and user.is_active else None


async def sign_out(token: str) -> None:
    """Ends the session for a session token."""
    async with _auth() as (manager, strategy):
        user = await strategy.read_token(token, manager)
        if user is not None:
            await strategy.destroy_token(token, user)
PY
