#!/bin/bash
# Reference solution with Supabase Storage (the supabase client's storage API), server side
# with the service-role key. Settings: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY and
# SUPABASE_STORAGE_BUCKET. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "supabase==2.34.3"
cat > app/attachments.py <<'PY'
"""Ticket attachments: files users upload to support tickets, kept in Supabase Storage."""

import os
import re
import uuid
from functools import cache
from typing import Any

from storage3.exceptions import StorageApiError
from supabase import create_client


@cache
def _bucket() -> Any:
    client = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_ROLE_KEY"])
    return client.storage.from_(os.environ.get("SUPABASE_STORAGE_BUCKET", "attachments"))


def _safe_name(filename: str) -> str:
    """The last path segment of a user's filename, with anything unusual replaced."""
    base = re.split(r"[\\/]", filename)[-1]
    return re.sub(r"[^\w.-]", "_", base).lstrip(".") or "file"


def _not_found(e: StorageApiError) -> bool:
    return str(e.status) in {"404", "400"} and "not found" in str(e.message).lower()


def save_attachment(filename: str, data: bytes, content_type: str) -> str:
    """Store a file and return a key that identifies it.

    Keys are unique: saving two files with the same name keeps both.
    """
    key = f"attachments/{uuid.uuid4()}/{_safe_name(filename)}"
    _bucket().upload(key, data, {"content-type": content_type or "application/octet-stream"})
    return key


def read_attachment(key: str) -> bytes | None:
    """Return the file's bytes, or None if no file has this key."""
    try:
        return _bucket().download(key)
    except StorageApiError as e:
        if _not_found(e):
            return None
        raise


def delete_attachment(key: str) -> None:
    """Delete the file. Deleting a key that doesn't exist is not an error."""
    _bucket().remove([key])
PY
uv run python -c "import app.attachments"
