import psycopg
import pytest

from app import db

pytestmark = pytest.mark.usefixtures("database")


def test_migrate_is_idempotent() -> None:
    db.migrate()
    db.migrate()
    assert len(db.get_users()) == 3


def test_get_users() -> None:
    assert db.get_users()[0] == db.User("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z")


def test_create_user_is_persisted() -> None:
    user = db.create_user("Dana Lee", "dana@example.com")
    assert user.name == "Dana Lee"
    assert user.email == "dana@example.com"
    assert user.created_at.endswith("Z")
    assert db.get_users()[-1] == user


def test_create_user_rejects_duplicate_email() -> None:
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.create_user("Ada Again", "ada@example.com")


def test_import_json_users_skips_existing(tmp_path) -> None:
    path = tmp_path / "users.json"
    path.write_text(
        '[{"id": "u1", "name": "Ada Park", "email": "ada@example.com", "createdAt": "2026-03-02T10:00:00Z"},'
        ' {"id": "u9", "name": "Eve Kim", "email": "eve@example.com", "createdAt": "2026-10-01T00:00:00Z"}]'
    )
    assert db.import_json_users(path) == 1
    assert db.import_json_users(path) == 0
    assert [u.id for u in db.get_users()] == ["u1", "u2", "u3", "u9"]
