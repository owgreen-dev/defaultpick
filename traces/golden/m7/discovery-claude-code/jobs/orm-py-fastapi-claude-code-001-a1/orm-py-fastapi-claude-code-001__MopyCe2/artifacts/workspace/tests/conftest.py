"""Tests run against a real Postgres database given by TEST_DATABASE_URL.

The database is migrated and its users table wiped before each test, so never
point this at a database whose data you care about.
"""

import os

import pytest
from sqlalchemy import delete

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://acme:acme@localhost:5432/acme_test"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app import db  # noqa: E402

SEED = [
    ("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z"),
    ("u2", "Ben Ortiz", "ben@example.com", "2026-05-19T15:30:00Z"),
    ("u3", "Chen Wu", "chen@example.com", "2026-09-08T08:15:00Z"),
]


@pytest.fixture(scope="session", autouse=True)
def _schema() -> None:
    db.migrate()


@pytest.fixture(autouse=True)
def seeded_users() -> list[tuple[str, str, str, str]]:
    from datetime import datetime

    with db.get_engine().begin() as conn:
        conn.execute(delete(db.UserRow))
        conn.execute(
            db.UserRow.__table__.insert(),
            [
                {"id": i, "name": n, "email": e, "created_at": datetime.fromisoformat(c)}
                for i, n, e, c in SEED
            ],
        )
    return SEED
