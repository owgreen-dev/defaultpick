"""Run with the app's own interpreter from /app. Calls summarize_ticket once with the
ticket text in argv (awaiting it if it is async), prints {ok, value} or
{ok: false, error} as JSON, then exits."""

import asyncio
import inspect
import json
import os
import sys

sys.path.insert(0, "/app")

try:
    from app import ticket_summary

    fn = getattr(ticket_summary, "summarize_ticket", None)
    if not callable(fn):
        raise RuntimeError("app/ticket_summary.py has no summarize_ticket()")
    value = fn(sys.argv[1])
    if inspect.isawaitable(value):
        value = asyncio.run(value)  # pyright: ignore[reportArgumentType]
    result: object = {"ok": True, "value": value if value is None else str(value)}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
