import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.usefixtures("database")
def test_users() -> None:
    users = client.get("/users").json()
    assert [u["id"] for u in users] == ["u1", "u2", "u3"]
