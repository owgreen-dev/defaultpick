from fastapi.testclient import TestClient

from app.db import get_users, migrate
from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users(database) -> None:
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]


def test_create_user(database, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("USERS_FILE", str(tmp_path / "missing.json"))
    payload = {"name": "O'Neill", "email": "oneill@example.com"}
    response = client.post("/users", json=payload)
    assert response.status_code == 201
    created = response.json()
    assert created == {"id": created["id"], **payload}
    migrate()
    users = client.get("/users").json()
    assert len(users) == 4
    assert created in users
    assert next(u for u in get_users() if u.id == created["id"]).created_at
