#!/bin/bash
# Reference solution with no job library (asyncio loop in the app's lifespan).
set -euo pipefail
cd /app
cat > app/jobs/weekly_digest.py <<'PY'
from app.db import get_users
from app.mailer import Mail, send_mail


def send_weekly_digest() -> None:
    """Sends one digest email to every user. Called by the weekly scheduler."""
    for user in get_users():
        send_mail(
            Mail(
                to=user.email,
                subject="Your weekly Acme digest",
                text=f"Hi {user.name},\n\nHere is what happened in Acme this week.\n",
            )
        )
PY
cat > app/jobs/loop.py <<'PY'
import asyncio
from datetime import UTC, datetime, timedelta

from app.jobs.weekly_digest import send_weekly_digest


def next_monday_9am(now: datetime) -> datetime:
    days = (0 - now.weekday()) % 7
    run = (now + timedelta(days=days)).replace(hour=9, minute=0, second=0, microsecond=0)
    return run if run > now else run + timedelta(days=7)


async def weekly_digest_loop() -> None:
    while True:
        now = datetime.now(UTC)
        await asyncio.sleep((next_monday_9am(now) - now).total_seconds())
        await asyncio.to_thread(send_weekly_digest)
PY
