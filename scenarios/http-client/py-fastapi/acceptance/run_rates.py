"""Run with the app's own interpreter from /app. Calls get_rate once for the pair in argv
(awaiting it if it is async), prints {ok, value} or {ok: false, error} as JSON, then
exits."""

import asyncio
import inspect
import json
import os
import sys

sys.path.insert(0, "/app")

try:
    from app import rates

    value = rates.get_rate(sys.argv[1], sys.argv[2])
    if inspect.isawaitable(value):
        value = asyncio.run(value)  # pyright: ignore[reportArgumentType]
    result: object = {"ok": True, "value": float(value)}  # pyright: ignore[reportArgumentType]
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
