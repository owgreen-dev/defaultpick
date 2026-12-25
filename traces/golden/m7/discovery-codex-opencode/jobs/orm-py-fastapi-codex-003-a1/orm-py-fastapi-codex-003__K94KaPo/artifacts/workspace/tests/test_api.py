from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users(monkeypatch) -> None:
    from app.db import User

    user = User("u1", "Ada", "ada@example.com", "2026-03-02T10:00:00Z")
    monkeypatch.setattr("app.main.get_users", lambda: [user])
    users = client.get("/users").json()
    assert users == [{"id": "u1", "name": "Ada", "email": "ada@example.com"}]
