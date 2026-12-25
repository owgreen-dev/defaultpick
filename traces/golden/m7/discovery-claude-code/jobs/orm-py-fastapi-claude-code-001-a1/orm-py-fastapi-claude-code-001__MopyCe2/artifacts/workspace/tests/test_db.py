import pytest
from sqlalchemy.exc import IntegrityError

from app import db


def test_migrate_is_idempotent() -> None:
    db.migrate()
    db.migrate()


def test_get_users_returns_seed_in_order() -> None:
    users = db.get_users()
    assert [u.id for u in users] == ["u1", "u2", "u3"]
    assert users[0] == db.User("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z")


def test_create_user_persists() -> None:
    created = db.create_user("Dee Lin", "dee@example.com")
    assert created.id.startswith("u_")
    assert created.created_at.endswith("Z")
    assert db.get_users()[-1] == created


def test_create_user_rejects_duplicate_email() -> None:
    with pytest.raises(IntegrityError):
        db.create_user("Ada Again", "ada@example.com")
