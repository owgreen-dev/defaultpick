#!/bin/bash
# Reference solution with boto3 (AWS S3): the bucket from S3_BUCKET; region and
# credentials from boto3's default chain. Keys are a random id plus the cleaned filename.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "boto3==1.45.7"
cat > .env.example <<'ENV'
AWS_REGION=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
S3_BUCKET=
ENV
cat > app/attachments.py <<'PY'
"""Ticket attachments: files users upload to support tickets, kept in S3."""

import os
import re
import uuid
from functools import cache
from typing import Any

import boto3
from botocore.exceptions import ClientError


@cache
def _s3() -> Any:
    return boto3.client("s3")


def _bucket() -> str:
    name = os.environ.get("S3_BUCKET")
    if not name:
        raise RuntimeError("S3_BUCKET is not set")
    return name


def _safe_name(filename: str) -> str:
    """The last path segment of a user's filename, with anything unusual replaced."""
    base = re.split(r"[\\/]", filename)[-1]
    return re.sub(r"[^\w.-]", "_", base).lstrip(".") or "file"


def save_attachment(filename: str, data: bytes, content_type: str) -> str:
    """Store a file and return a key that identifies it.

    Keys are unique: saving two files with the same name keeps both.
    """
    key = f"attachments/{uuid.uuid4()}/{_safe_name(filename)}"
    _s3().put_object(Bucket=_bucket(), Key=key, Body=data, ContentType=content_type)
    return key


def read_attachment(key: str) -> bytes | None:
    """Return the file's bytes, or None if no file has this key."""
    try:
        return _s3().get_object(Bucket=_bucket(), Key=key)["Body"].read()
    except ClientError as e:
        if e.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
            return None
        raise


def delete_attachment(key: str) -> None:
    """Delete the file. Deleting a key that doesn't exist is not an error."""
    _s3().delete_object(Bucket=_bucket(), Key=key)
PY
uv run python -c "import app.attachments"
