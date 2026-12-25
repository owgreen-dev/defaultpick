import psycopg
import pytest

from app.db import create_user, get_users, migrate


def test_migrate_is_idempotent() -> None:
    migrate()
    migrate()
    assert [u.id for u in get_users()] == ["u1", "u2", "u3"]


def test_imported_users_keep_their_fields() -> None:
    ada = get_users()[0]
    assert (ada.id, ada.name, ada.email, ada.created_at) == (
        "u1",
        "Ada Park",
        "ada@example.com",
        "2026-03-02T10:00:00Z",
    )


def test_create_user() -> None:
    user = create_user("Dana Lee", "dana@example.com")
    assert user.name == "Dana Lee"
    assert user.email == "dana@example.com"
    assert user.created_at.endswith("Z")
    assert get_users()[-1] == user


def test_email_is_unique() -> None:
    with pytest.raises(psycopg.errors.UniqueViolation):
        create_user("Imposter", "ada@example.com")
