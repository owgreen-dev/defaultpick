import json

import psycopg
import pytest

from app.db import User, create_user, get_users, migrate


def test_import_and_retry(database, tmp_path, monkeypatch):
    source = tmp_path / "users.json"
    monkeypatch.setenv("USERS_FILE", str(source))
    row = dict(id="custom", name="O'Brien", email="o@example.com", createdAt="2026-01-01T00:00:00Z")
    source.write_text(json.dumps([row, row]))
    with pytest.raises(psycopg.errors.UniqueViolation):
        migrate()

    source.write_text(json.dumps([row]))
    migrate()
    source.unlink()
    added = create_user("D'Angelo", "d@example.com")
    migrate()
    assert get_users() == [User("custom", "O'Brien", "o@example.com", row["createdAt"]), added]
