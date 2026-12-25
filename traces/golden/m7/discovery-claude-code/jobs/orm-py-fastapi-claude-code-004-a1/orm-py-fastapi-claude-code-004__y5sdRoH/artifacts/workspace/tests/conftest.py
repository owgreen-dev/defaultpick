import os

import psycopg
import pytest

from app import db


@pytest.fixture(autouse=True)
def fresh_db():
    """Each test gets a freshly migrated database (requires DATABASE_URL)."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL not set; these tests need a Postgres database")
    with psycopg.connect(url) as conn:
        conn.execute("DROP TABLE IF EXISTS users")
    db.migrate()
