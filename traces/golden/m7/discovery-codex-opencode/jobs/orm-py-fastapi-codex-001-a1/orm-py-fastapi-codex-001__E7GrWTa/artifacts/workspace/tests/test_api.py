from fastapi.testclient import TestClient

from app.db import migrate
from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_users(database) -> None:
    migrate()
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]
