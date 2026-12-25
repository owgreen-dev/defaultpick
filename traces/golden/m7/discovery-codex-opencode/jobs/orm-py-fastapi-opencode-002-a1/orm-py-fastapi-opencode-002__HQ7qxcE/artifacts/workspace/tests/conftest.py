import os

import pytest

# Tests wipe the users table, so they only run against TEST_DATABASE_URL.
if not os.environ.get("TEST_DATABASE_URL"):
    pytest.exit("Set TEST_DATABASE_URL to a disposable Postgres database to run the tests", returncode=2)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from app import db  # noqa: E402


@pytest.fixture(autouse=True)
def seeded_db() -> None:
    db.migrate()
    with db._connect() as conn:
        conn.execute("TRUNCATE users")
    db.import_users_from_json()
