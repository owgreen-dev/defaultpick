"""Run with the app's own interpreter from /app. Calls the entry point once, then exits
even if the job library left threads or connections open."""

import asyncio
import inspect
import os
import sys
import traceback

sys.path.insert(0, "/app")
try:
    from app.jobs.weekly_digest import send_weekly_digest

    result = send_weekly_digest()
    if inspect.isawaitable(result):
        asyncio.run(result)  # pyright: ignore[reportArgumentType]
except BaseException:
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
