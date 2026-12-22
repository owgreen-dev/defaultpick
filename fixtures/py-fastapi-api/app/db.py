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


def get_users() -> list[User]:
    """Returns every user in the workspace."""
    rows = json.loads(_users_file().read_text())
    return [User(r["id"], r["name"], r["email"], r["createdAt"]) for r in rows]
