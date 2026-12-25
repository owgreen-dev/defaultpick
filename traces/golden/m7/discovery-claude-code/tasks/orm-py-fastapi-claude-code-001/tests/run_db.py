"""Run with the app's own interpreter from /app. Runs one data-layer call in its own
process (migrate | create <json> | list), prints the result as JSON, then exits even if a
connection pool is still open. Users may come back as dataclasses, ORM objects, dicts or
pydantic models; only id, name and email are read."""

import asyncio
import inspect
import json
import os
import sys
import traceback

sys.path.insert(0, "/app")


def _field(u: object, name: str) -> object:
    if isinstance(u, dict):
        return u.get(name)
    return getattr(u, name, None)


def _user(u: object) -> dict[str, str | None]:
    return {
        k: (None if _field(u, k) is None else str(_field(u, k))) for k in ("id", "name", "email")
    }


def _wait(value: object) -> object:
    return asyncio.run(value) if inspect.isawaitable(value) else value  # pyright: ignore[reportArgumentType]


try:
    from app import db

    op = sys.argv[1]
    if op == "migrate":
        _wait(db.migrate())
        out: object = None
    elif op == "create":
        row = json.loads(sys.argv[2])
        out = _user(_wait(db.create_user(row["name"], row["email"])))
    elif op == "list":
        out = [_user(u) for u in _wait(db.get_users())]  # pyright: ignore[reportGeneralTypeIssues]
    else:
        raise SystemExit(f"unknown op {op}")
    print("@@RESULT@@" + json.dumps(out))
except BaseException:
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
