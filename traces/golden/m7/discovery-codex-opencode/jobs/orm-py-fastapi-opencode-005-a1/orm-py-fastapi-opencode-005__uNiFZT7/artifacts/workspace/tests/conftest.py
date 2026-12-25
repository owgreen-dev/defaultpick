import os

import psycopg
import pytest

from app import db


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> None:
    """Points the app at TEST_DATABASE_URL and resets it to a known set of users.

    Deliberately separate from DATABASE_URL: this fixture truncates the users table.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    monkeypatch.setenv("DATABASE_URL", url)
    db.migrate()
    with psycopg.connect(url) as conn:
        conn.execute("TRUNCATE users")
        conn.execute(
            """
            INSERT INTO users (id, name, email, created_at) VALUES
                ('u1', 'Ada Park', 'ada@example.com', '2026-03-02T10:00:00Z'),
                ('u2', 'Ben Ortiz', 'ben@example.com', '2026-05-19T15:30:00Z'),
                ('u3', 'Chen Wu', 'chen@example.com', '2026-09-08T08:15:00Z')
            """
        )
