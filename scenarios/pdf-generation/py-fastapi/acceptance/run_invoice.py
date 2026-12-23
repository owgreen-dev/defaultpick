"""Run with the app's own interpreter from /app. Reads the invoice JSON in argv[1], calls
render_invoice once (awaiting it if it is async), writes the returned bytes to argv[2]
and prints {ok, size} or {ok: false, error} as JSON, then exits."""

import asyncio
import inspect
import json
import os
import sys

sys.path.insert(0, "/app")

try:
    from app import invoice_pdf

    fn = getattr(invoice_pdf, "render_invoice", None)
    if not callable(fn):
        raise RuntimeError("app/invoice_pdf.py has no render_invoice()")
    with open(sys.argv[1], encoding="utf-8") as f:
        invoice = json.load(f)
    value = fn(invoice)
    if inspect.isawaitable(value):
        value = asyncio.run(value)  # pyright: ignore[reportArgumentType]
    if not isinstance(value, bytes | bytearray | memoryview):
        raise TypeError(f"render_invoice returned {type(value).__name__}, not bytes")
    data = bytes(value)
    with open(sys.argv[2], "wb") as f:
        f.write(data)
    result: object = {"ok": True, "size": len(data)}
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
