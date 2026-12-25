"""User storage backed by Postgres (SQLAlchemy 2 + psycopg 3, schema via Alembic)."""

import os
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from sqlalchemy import DateTime, Engine, MetaData, String, create_engine, func, insert, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROOT = Path(__file__).resolve().parent.parent


class Base(DeclarativeBase):
    # Deterministic constraint names so Alembic migrations stay reproducible.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str  # ISO 8601, UTC, e.g. "2026-03-02T10:00:00Z"


def database_url() -> str:
    """Connection URL, e.g. postgresql+psycopg://user:pass@host:5432/acme."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set (e.g. postgresql+psycopg://acme:acme@localhost:5432/acme)"
        )
    return url


@cache
def get_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


def _to_iso(ts: datetime) -> str:
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice: Alembic only
    applies revisions the database hasn't seen yet.
    """
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.attributes["configure_logger"] = False  # leave the app's logging config alone
    command.upgrade(cfg, "head")


def get_users() -> list[User]:
    """Returns every user in the workspace, oldest first."""
    stmt = select(UserRow).order_by(UserRow.created_at, UserRow.id)
    with get_engine().connect() as conn:
        return [User(r.id, r.name, r.email, _to_iso(r.created_at)) for r in conn.execute(stmt)]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it.

    Raises sqlalchemy.exc.IntegrityError if the email is already taken.
    """
    stmt = (
        insert(UserRow)
        .values(id=f"u_{uuid.uuid4().hex}", name=name, email=email)
        .returning(UserRow.id, UserRow.name, UserRow.email, UserRow.created_at)
    )
    with get_engine().begin() as conn:
        r = conn.execute(stmt).one()
    return User(r.id, r.name, r.email, _to_iso(r.created_at))
