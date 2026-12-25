import json

import psycopg
import pytest

from app import db
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users(database) -> None:
    db.migrate()
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]


def test_migration_and_create(database, monkeypatch, tmp_path):
    db.migrate()
    original = db.get_users()
    assert original[0].created_at == "2026-03-02T10:00:00Z"
    monkeypatch.setenv("USERS_FILE", str(tmp_path / "missing.json"))
    created = db.create_user("O'Neil", "oneil@example.org")
    db.migrate()
    assert db.get_users() == [*original, created]
    assert client.get("/users").json()[-1] == {
        "id": created.id, "name": "O'Neil", "email": "oneil@example.org"
    }


def test_failed_import_can_retry(database, monkeypatch, tmp_path):
    source = tmp_path / "users.json"
    monkeypatch.setenv("USERS_FILE", str(source))
    row = {"id": "old", "name": "Ann", "email": "a@example.org", "createdAt": "2026-01-01T00:00:00Z"}
    source.write_text(json.dumps([row, row]))
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.migrate()
    source.write_text(json.dumps([row]))
    db.migrate()
    assert [user.id for user in db.get_users()] == ["old"]
