import os
from argparse import Namespace
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from app import db
from app.manage import DEFAULT_USERS_FILE, cmd_import_users

# Tests drop and recreate the schema, so they use a dedicated variable rather
# than DATABASE_URL to avoid ever pointing at a real database by accident.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def database() -> Iterator[None]:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS users, schema_migrations")
    db.migrate()
    yield
    db.close_pool()


@pytest.fixture
def seeded(database: None) -> Path:
    """Resets the users table to the legacy JSON fixtures."""
    with db.get_pool().connection() as conn:
        conn.execute("TRUNCATE users")
    cmd_import_users(Namespace(file=str(DEFAULT_USERS_FILE)))
    return DEFAULT_USERS_FILE
