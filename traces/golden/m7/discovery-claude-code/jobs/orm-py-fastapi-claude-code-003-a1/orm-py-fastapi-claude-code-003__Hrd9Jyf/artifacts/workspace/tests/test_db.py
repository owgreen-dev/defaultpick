import psycopg
import pytest

from app import db


def test_migrate_is_idempotent() -> None:
    # The fixture already migrated; running again must be a no-op.
    assert db.migrate() == []
    assert db.migrate() == []


def test_get_users_preserves_imported_data() -> None:
    first = db.get_users()[0]
    assert first == db.User("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z")


def test_create_user() -> None:
    user = db.create_user("Dee Lin", "dee@example.com")
    assert user.id.startswith("u_")
    assert user.created_at.endswith("Z") or "+" in user.created_at
    assert db.get_users()[-1] == user


def test_create_user_rejects_duplicate_email() -> None:
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.create_user("Ada Again", "ada@example.com")


def test_reimport_skips_existing() -> None:
    from app.import_users import DEFAULT_FILE, import_users

    assert import_users(DEFAULT_FILE) == 0
