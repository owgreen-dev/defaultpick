import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users() -> None:
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]


def test_create_user() -> None:
    user = db.create_user("Dana Lee", "dana@example.com")
    assert user.id.startswith("u_")
    assert user.created_at.endswith("Z")
    ids = [u["id"] for u in client.get("/users").json()]
    assert ids == ["u1", "u2", "u3", user.id]


def test_create_user_duplicate_email() -> None:
    with pytest.raises(db.EmailAlreadyExists):
        db.create_user("Ada Again", "ADA@example.com")


def test_migrate_is_idempotent() -> None:
    db.migrate()
    db.migrate()
    assert len(db.get_users()) == 3
