import os
from pathlib import Path

import psycopg
import pytest

FIXTURE_USERS = Path(__file__).resolve().parent.parent / "data" / "users.json"


@pytest.fixture(autouse=True)
def database(monkeypatch: pytest.MonkeyPatch):
    """Point the app at TEST_DATABASE_URL with a fresh, migrated schema.

    WARNING: drops and recreates the `public` schema of that database, so
    never point it at real data.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set (see README)")
    monkeypatch.setenv("DATABASE_URL", url)
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")

    from app.db import migrate
    from app.import_users import import_users

    migrate()
    import_users(FIXTURE_USERS)
    yield url
