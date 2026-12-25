import pgembed
import pytest
from app import db
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


@pytest.fixture
def database(tmp_path, monkeypatch):
    with pgembed.get_server(tmp_path / "db") as server:
        monkeypatch.setenv("DATABASE_URL", server.get_uri())
        monkeypatch.delenv("USERS_FILE", raising=False)
        db.migrate()
        try:
            yield
        finally:
            db.close_pool()


def test_users(database) -> None:
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]


def test_persistence(database, monkeypatch, tmp_path):
    original = db.get_users()
    assert original[0].created_at == "2026-03-02T10:00:00Z"
    monkeypatch.setenv("USERS_FILE", str(tmp_path / "missing.json"))
    user = db.create_user("O'Brien", "ob@example.com")
    db.close_pool()
    db.migrate()
    assert db.get_users() == [*original, user]
