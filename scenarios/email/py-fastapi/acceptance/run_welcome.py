"""Run with the app's own interpreter from /app. Sends one welcome email to the user
given as JSON in argv[1], then exits even if the email client left threads open."""

import asyncio
import inspect
import json
import os
import sys
import traceback

sys.path.insert(0, "/app")
try:
    from app.db import User
    from app.emails.welcome import send_welcome_email

    row = json.loads(sys.argv[1])
    result = send_welcome_email(User(row["id"], row["name"], row["email"], row["createdAt"]))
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
