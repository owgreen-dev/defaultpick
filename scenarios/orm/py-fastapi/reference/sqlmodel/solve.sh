#!/bin/bash
# Reference solution with SQLModel (psycopg 3 driver, schema from metadata). Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add sqlmodel==0.0.51 "psycopg[binary]==3.3.10"
cat > app/db.py <<'PY'
import os
import uuid
from datetime import UTC, datetime
from functools import cache

from sqlalchemy import Engine
from sqlmodel import Field, Session, SQLModel, create_engine, select


class User(SQLModel, table=True):
    __tablename__ = "users"  # pyright: ignore[reportAssignmentType]

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    email: str = Field(unique=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


@cache
def _engine() -> Engine:
    url = os.environ["DATABASE_URL"].replace("postgres://", "postgresql+psycopg://", 1)
    return create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))


def migrate() -> None:
    """Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice."""
    SQLModel.metadata.create_all(_engine())


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with Session(_engine()) as session:
        return list(session.exec(select(User)).all())


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with Session(_engine()) as session:
        user = User(name=name, email=email)
        session.add(user)
        session.commit()
        session.refresh(user)
        return user
PY
printf 'DATABASE_URL=postgresql://user:password@localhost:5432/acme\n' > .env.example
