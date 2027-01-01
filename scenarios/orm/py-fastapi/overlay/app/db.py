"""Reads and writes the workspace's users.

Deploy scripts and other programs call migrate, get_users and create_user directly, so each
must work on its own, without the app running.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class User:
    id: str
    name: str
    email: str
    created_at: str


def _users_file() -> Path:
    """Path to the users store. Override with USERS_FILE."""
    default = Path(__file__).resolve().parent.parent / "data" / "users.json"
    return Path(os.environ.get("USERS_FILE", default))


def migrate() -> None:
    """Creates or updates the database schema.

    Runs on every deploy, so it must be safe to run twice.
    """
    raise NotImplementedError("not implemented")


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    rows = json.loads(_users_file().read_text())
    return [User(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows]


def create_user(name: str, email: str) -> User:
    """Saves a new user and returns it."""
    raise NotImplementedError(f"not implemented (create_user {email})")
