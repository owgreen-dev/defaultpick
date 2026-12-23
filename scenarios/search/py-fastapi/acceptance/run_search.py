"""Run with the app's own interpreter from /app. Reads a JSON list of [query, limit] pairs
from argv[1], calls search_articles for each in order (awaiting it if it is async), prints
{ok, values} or {ok: false, error} as JSON, then exits."""

import asyncio
import inspect
import json
import os
import sys

sys.path.insert(0, "/app")


async def _all(fn, queries):
    out = []
    for q, n in queries:
        value = fn(q, n)
        if inspect.isawaitable(value):
            value = await value
        out.append(list(value) if isinstance(value, tuple) else value)
    return out


try:
    from app import search

    fn = getattr(search, "search_articles", None)
    if not callable(fn):
        raise RuntimeError("app/search.py has no search_articles()")
    with open(sys.argv[1], encoding="utf-8") as f:
        queries = json.load(f)
    result: object = {"ok": True, "values": asyncio.run(_all(fn, queries))}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
