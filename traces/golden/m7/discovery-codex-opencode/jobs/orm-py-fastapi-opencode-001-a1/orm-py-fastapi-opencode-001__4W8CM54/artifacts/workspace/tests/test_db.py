from argparse import Namespace
from pathlib import Path

import pytest

from app import db
from app.manage import cmd_import_users


def test_migrate_is_idempotent(database: None) -> None:
    assert db.migrate() == []


def test_get_users_preserves_legacy_data(seeded: Path) -> None:
    users = db.get_users()
    assert users[0] == db.User("u1", "Ada Park", "ada@example.com", "2026-03-02T10:00:00Z")
    assert [u.id for u in users] == ["u1", "u2", "u3"]


def test_create_user(seeded: Path) -> None:
    user = db.create_user("Dana Lee", "dana@example.com")
    assert user.name == "Dana Lee"
    assert user.id and user.created_at.endswith("Z")
    assert db.get_users()[-1] == user


def test_create_user_rejects_duplicate_email(seeded: Path) -> None:
    with pytest.raises(db.EmailAlreadyExists):
        db.create_user("Ada Again", "ADA@example.com")


def test_import_is_idempotent(seeded: Path) -> None:
    cmd_import_users(Namespace(file=str(seeded)))
    assert len(db.get_users()) == 3
