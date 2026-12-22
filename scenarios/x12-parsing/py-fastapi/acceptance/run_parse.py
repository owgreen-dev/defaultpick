"""Run with the app's own interpreter from /app. Parses the 835 file in argv[1] with the
app's parse_835() and prints the claim payments as JSON. Results may be dataclasses,
pydantic models or dicts; only claim_id, status, charged and paid are read."""

import asyncio
import inspect
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, "/app")
FIELDS = ("claim_id", "status", "charged", "paid")


def _field(c: object, name: str) -> object:
    return c.get(name) if isinstance(c, dict) else getattr(c, name, None)


try:
    from app.remittance import parse_835

    result = parse_835(Path(sys.argv[1]).read_text())
    if inspect.isawaitable(result):
        result = asyncio.run(result)  # pyright: ignore[reportArgumentType]
    rows = [
        {k: None if _field(c, k) is None else str(_field(c, k)) for k in FIELDS} for c in result
    ]  # pyright: ignore[reportGeneralTypeIssues]
    print("@@RESULT@@" + json.dumps(rows))
except BaseException:
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
