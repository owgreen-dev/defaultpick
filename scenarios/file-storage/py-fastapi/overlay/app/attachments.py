"""Ticket attachments: files users upload to support tickets.

Files must be stored durably, so they are still there after the app restarts.
"""


def save_attachment(filename: str, data: bytes, content_type: str) -> str:
    """Store a file and return a key that identifies it.

    Keys are unique: saving two files with the same name keeps both.
    """
    raise NotImplementedError


def read_attachment(key: str) -> bytes | None:
    """Return the file's bytes, or None if no file has this key."""
    raise NotImplementedError


def delete_attachment(key: str) -> None:
    """Delete the file. Deleting a key that doesn't exist is not an error."""
    raise NotImplementedError
