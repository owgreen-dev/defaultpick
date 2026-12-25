import psycopg
import pytest

from app import db


def test_migrate_is_idempotent() -> None:
    db.migrate()
    db.migrate()
    assert len(db.get_users()) == 3


def test_import_is_idempotent() -> None:
    assert db.import_users_from_json() == 0
    assert len(db.get_users()) == 3


def test_imported_fields() -> None:
    assert db.get_users()[0] == db.User("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z")


def test_create_user() -> None:
    user = db.create_user("Dana Kim", "dana@example.com")
    assert user.name == "Dana Kim"
    assert user in db.get_users()


def test_create_user_rejects_duplicate_email() -> None:
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.create_user("Ada Again", "ada@example.com")
