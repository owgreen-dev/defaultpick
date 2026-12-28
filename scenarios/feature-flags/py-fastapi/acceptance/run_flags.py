"""Run with the app's own interpreter from /app. Reads a JSON list of users from argv[1],
calls is_new_checkout_enabled for each in order (awaiting it if it is async), prints
{ok, values} or {ok: false, error} as JSON, then exits without waiting for SDK threads."""

import asyncio
import inspect
import json
import os
import sys

START_APP = os.environ.get("STACKPICKS_APP_START") == "1"
if START_APP:  # set-up rule (h), see appstart.py; found next to this file, before /app
    from appstart.appstart import in_app

sys.path.insert(0, "/app")


async def _all(fn, users):
    out = []
    for user in users:
        value = fn(user)
        if inspect.isawaitable(value):
            value = await value
        out.append(value)
    return out


try:
    from app import feature_flags

    fn = getattr(feature_flags, "is_new_checkout_enabled", None)
    if not callable(fn):
        raise RuntimeError("app/feature_flags.py has no is_new_checkout_enabled()")
    with open(sys.argv[1], encoding="utf-8") as f:
        users = json.load(f)
    values = asyncio.run(in_app(_all, fn, users) if START_APP else _all(fn, users))
    result: object = {"ok": True, "values": values}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
