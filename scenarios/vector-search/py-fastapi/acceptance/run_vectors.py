"""Run with the app's own interpreter from /app. Reads a JSON list of operations from
argv[1] (["search", question, limit, category] or ["add", article]), runs them in order
(awaiting async functions), prints {ok, values} or {ok: false, error} as JSON, then exits."""

import asyncio
import inspect
import json
import os
import sys

sys.path.insert(0, "/app")


async def _run(mod, ops):
    out = []
    for op in ops:
        if op[0] == "search":
            _, question, limit, category = op
            value = mod.semantic_search(question, limit=limit, category=category)
        else:
            value = mod.add_article(op[1])
        if inspect.isawaitable(value):
            value = await value
        out.append(list(value) if isinstance(value, tuple) else value)
    return out


try:
    from app import semantic_search as mod

    for name in ("semantic_search", "add_article"):
        if not callable(getattr(mod, name, None)):
            raise RuntimeError(f"app/semantic_search.py has no {name}()")
    with open(sys.argv[1], encoding="utf-8") as f:
        ops = json.load(f)
    result: object = {"ok": True, "values": asyncio.run(_run(mod, ops))}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
