import os
from uuid import uuid4

import psycopg
import pytest
from psycopg.conninfo import make_conninfo


@pytest.fixture
def database(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to run PostgreSQL integration tests")
    schema = f"test_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
        try:
            monkeypatch.setenv("DATABASE_URL", make_conninfo(url, options=f"-csearch_path={schema}"))
            monkeypatch.delenv("USERS_FILE", raising=False)
            yield
        finally:
            conn.execute(f"DROP SCHEMA {schema} CASCADE")
