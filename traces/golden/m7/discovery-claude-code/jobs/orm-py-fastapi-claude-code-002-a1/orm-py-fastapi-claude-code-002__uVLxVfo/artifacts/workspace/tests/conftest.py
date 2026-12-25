import os

import pytest

from app.db import migrate


@pytest.fixture(scope="session", autouse=True)
def _database() -> None:
    """Tests run against the Postgres at DATABASE_URL (use a throwaway database)."""
    if not os.environ.get("DATABASE_URL"):
        pytest.exit("DATABASE_URL must point at a test Postgres database", returncode=1)
    migrate()
    migrate()  # must be safe to run twice
