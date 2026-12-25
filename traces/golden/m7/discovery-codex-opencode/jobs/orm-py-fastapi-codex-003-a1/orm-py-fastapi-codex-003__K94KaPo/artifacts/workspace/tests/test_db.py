import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.conninfo import make_conninfo

from app import db


@pytest.fixture
def database(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL for PostgreSQL tests")
    schema = f"test_{uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
        try:
            isolated = make_conninfo(url, options=f"-csearch_path={schema}")
            monkeypatch.setenv("DATABASE_URL", isolated)
            monkeypatch.setenv("USERS_FILE", str(Path(__file__).parents[1] / "data/users.json"))
            yield
        finally:
            db.close_pool()
            conn.execute(f"DROP SCHEMA {schema} CASCADE")


def test_import_and_create(database, monkeypatch, tmp_path):
    db.migrate()
    initial = db.get_users()
    assert [u.id for u in initial] == ["u1", "u2", "u3"]
    assert initial[0].created_at == "2026-03-02T10:00:00Z"
    user = db.create_user("O'Neil", "oneil@example.com")
    monkeypatch.setenv("USERS_FILE", str(tmp_path / "missing"))
    db.migrate()
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.create_user("Duplicate", user.email)
    assert db.get_users() == [*initial, user]


def test_failed_import_can_retry(database, monkeypatch, tmp_path):
    with monkeypatch.context() as patch:
        patch.setenv("USERS_FILE", str(tmp_path / "missing"))
        with pytest.raises(FileNotFoundError):
            db.migrate()
    db.migrate()
    assert len(db.get_users()) == 3
