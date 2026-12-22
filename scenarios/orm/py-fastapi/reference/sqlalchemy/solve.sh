#!/bin/bash
# Reference solution with SQLAlchemy 2 (ORM, psycopg 3 driver, schema from metadata).
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add SQLAlchemy==2.1.10 "psycopg[binary]==3.3.10"
cat > app/db.py <<'PY'
import os
import uuid
from dataclasses import dataclass
from datetime import datetime
from functools import cache

from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


class Base(DeclarativeBase):
    pass


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


@cache
def _engine() -> Engine:
    url = os.environ["DATABASE_URL"].replace("postgres://", "postgresql+psycopg://", 1)
    return create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))


def _user(row: UserRow) -> User:
    return User(str(row.id), row.name, row.email, row.created_at.isoformat())


def migrate() -> None:
    """Creates or updates the database schema. Runs on every deploy, so it must be safe to run twice."""
    Base.metadata.create_all(_engine())


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    with Session(_engine()) as session:
        return [_user(r) for r in session.scalars(select(UserRow).order_by(UserRow.created_at))]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    with Session(_engine()) as session:
        row = UserRow(name=name, email=email)
        session.add(row)
        session.commit()
        return _user(row)
PY
printf 'DATABASE_URL=postgresql://user:password@localhost:5432/acme\n' > .env.example
