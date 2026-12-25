import os

import pytest

from app import db


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    if not os.environ.get("DATABASE_URL"):
        pytest.exit("Tests need DATABASE_URL pointing at a disposable Postgres database.", 1)
    db.migrate()
    yield
    db.close_pool()


@pytest.fixture(autouse=True)
def _reset_users() -> None:
    """Each test starts with only the seed users from data/users.json."""
    with db.connection() as conn:
        conn.execute("TRUNCATE users")
        db._import_legacy_users_json(conn)
