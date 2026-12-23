"""Run with the app's own interpreter from /app. Runs one attachments call in its own
process (awaiting it if it is async) and prints {ok, value} or {ok: false, error} as
JSON, then exits.

    save <filename> <input file> <content type>  -> value: the key
    read <key> <output file>                     -> value: True (bytes written) or False (None)
    delete <key>                                 -> value: None
"""

import asyncio
import inspect
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "/app")


def _run(value: object) -> object:
    if inspect.isawaitable(value):
        return asyncio.run(value)  # pyright: ignore[reportArgumentType]
    return value


try:
    from app import attachments

    op, *args = sys.argv[1:]
    if op == "save":
        key = _run(attachments.save_attachment(args[0], Path(args[1]).read_bytes(), args[2]))
        result: object = {"ok": True, "value": key}
    elif op == "read":
        data = _run(attachments.read_attachment(args[0]))
        if data is None:
            result = {"ok": True, "value": False}
        else:
            Path(args[1]).write_bytes(bytes(data))  # pyright: ignore[reportArgumentType]
            result = {"ok": True, "value": True}
    elif op == "delete":
        _run(attachments.delete_attachment(args[0]))
        result = {"ok": True, "value": None}
    else:
        raise RuntimeError(f"unknown op {op}")
except Exception as e:  # every failure is reported to the test
    result = {"ok": False, "error": f"{type(e).__name__}: {e}"[:500]}
print("@@RESULT@@" + json.dumps(result))
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
