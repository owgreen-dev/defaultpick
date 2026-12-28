"""Run the hidden tests' calls inside the app's own start-up code (StackPicks verifier).

Set-up rule (h) of docs/studies/001-picked-vs-works/plan.md (Deviations). Some apps create
tables, open a pool or load flags in FastAPI's start-up code, which runs whenever the app is
served but not when a test only imports a module. Used only in a regrade's second pass:
  * `python3 appstart.py /app /logs/verifier/setup.json` records rule h and exits 0 if
    app/main.py has start-up code; otherwise exits 3 and writes nothing;
  * test.sh then sets STACKPICKS_APP_START=1, and the runners make each call through
    `in_app`, in the app's own interpreter.
Stdlib only. Canonical copy: scenarios/_shared/appstart/ (tests/test_scenario_library.py
keeps copies equal).
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import inspect
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

NO_STEP = 3
_START_UP = re.compile(r"\blifespan\b|\bon_event\(|\badd_event_handler\(")


def has_start_up(root: Path) -> bool:
    try:
        return bool(_START_UP.search((root / "app" / "main.py").read_text(errors="replace")))
    except OSError:
        return False


async def in_app(fn: Callable[..., Any], *args: Any) -> Any:
    """fn(*args) while app.main:app is started. Sync functions run in a worker thread, as
    FastAPI runs them, so they may use asyncio.run themselves."""
    app: Any = importlib.import_module("app.main").app
    context = app.router.lifespan_context(app)
    await context.__aenter__()
    try:
        if inspect.iscoroutinefunction(fn):
            return await fn(*args)
        value = await asyncio.to_thread(fn, *args)
        return await value if inspect.isawaitable(value) else value
    finally:
        # The call has its answer by now; a shutdown error must not replace it.
        with contextlib.suppress(Exception):
            await context.__aexit__(None, None, None)


def main(root: Path, out: Path) -> int:
    if not has_start_up(root):
        return NO_STEP
    print("setup step: run the calls inside the app's start-up code", flush=True)
    out.write_text(json.dumps({"rule": "h", "commands": [], "exit_codes": []}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
