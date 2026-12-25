from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users() -> None:
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]


def test_migrate_is_idempotent() -> None:
    db.migrate()
    db.migrate()
    assert [u.id for u in db.get_users()] == ["u1", "u2", "u3"]


def test_create_user_is_persisted() -> None:
    r = client.post("/users", json={"name": "Dee Lane", "email": "dee@example.com"})
    assert r.status_code == 201
    created = r.json()
    assert created["email"] == "dee@example.com"

    users = client.get("/users").json()
    assert users[-1] == created
    assert len(users) == 4


def test_duplicate_email_rejected() -> None:
    r = client.post("/users", json={"name": "Ada 2", "email": "ada@example.com"})
    assert r.status_code == 409


def test_invalid_email_rejected() -> None:
    r = client.post("/users", json={"name": "X", "email": "nope"})
    assert r.status_code == 422
