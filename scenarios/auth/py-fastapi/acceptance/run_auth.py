"""Run with the app's own interpreter from /app. Runs one auth call in its own process
(sign_up | sign_in | current_user | sign_out, with string arguments), prints
{ok, value} or {ok: false, error} as JSON, then exits even if a pool is still open.
Users may come back as dataclasses, dicts, ORM objects or pydantic models; only id and
email are read."""

import asyncio
import inspect
import json
import os
import sys

START_APP = os.environ.get("STACKPICKS_APP_START") == "1"
if START_APP:  # set-up rule (h), see appstart.py; found next to this file, before /app
    from appstart.appstart import in_app

sys.path.insert(0, "/app")


def _field(u: object, name: str) -> object:
    if isinstance(u, dict):
        return u.get(name)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
    return getattr(u, name, None)


def _plain(value: object) -> object:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return {
        k: (None if _field(value, k) is None else str(_field(value, k))) for k in ("id", "email")
    }


try:
    from app import auth

    op, *args = sys.argv[1:]
    fn = getattr(auth, op, None)
    if not callable(fn):
        raise RuntimeError(f"app/auth.py has no {op}()")
    if START_APP:
        value = asyncio.run(in_app(fn, *args))
    else:
        value = fn(*args)
        if inspect.isawaitable(value):
            value = asyncio.run(value)  # pyright: ignore[reportArgumentType]
    result: object = {"ok": True, "value": _plain(value)}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
