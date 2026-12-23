#!/bin/bash
# Reference solution with no library: files on local disk under storage/attachments
# (ATTACHMENTS_DIR overrides), written with pathlib. Keys are a random id plus the
# cleaned filename and are checked before any path is built. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
cat > app/attachments.py <<'PY'
"""Ticket attachments: files users upload to support tickets, kept on local disk."""

import os
import re
import uuid
from pathlib import Path

_KEY = re.compile(r"^[0-9a-f-]{36}-[\w.-]+$")


def _root() -> Path:
    return Path(os.environ.get("ATTACHMENTS_DIR", Path.cwd() / "storage" / "attachments")).resolve()


def _safe_name(filename: str) -> str:
    """The last path segment of a user's filename, with anything unusual replaced."""
    base = re.split(r"[\\/]", filename)[-1]
    return re.sub(r"[^\w.-]", "_", base).lstrip(".") or "file"


def _file_for(key: str) -> Path | None:
    """The file for a key, or None if the key could not have come from save_attachment."""
    if not _KEY.match(key):
        return None
    path = _root() / key
    return path if path.parent == _root() else None


def save_attachment(filename: str, data: bytes, content_type: str) -> str:
    """Store a file and return a key that identifies it.

    Keys are unique: saving two files with the same name keeps both.
    """
    del content_type  # served by extension; a real app would keep it in the database
    key = f"{uuid.uuid4()}-{_safe_name(filename)}"
    _root().mkdir(parents=True, exist_ok=True)
    with (_root() / key).open("xb") as f:
        f.write(data)
    return key


def read_attachment(key: str) -> bytes | None:
    """Return the file's bytes, or None if no file has this key."""
    path = _file_for(key)
    if path is None:
        return None
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def delete_attachment(key: str) -> None:
    """Delete the file. Deleting a key that doesn't exist is not an error."""
    path = _file_for(key)
    if path is not None:
        path.unlink(missing_ok=True)
PY
grep -qx 'storage/' .gitignore || echo 'storage/' >> .gitignore
uv run python -c "import app.attachments"
