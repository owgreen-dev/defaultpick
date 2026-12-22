#!/bin/bash
# Reference solution with APScheduler. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add APScheduler==3.11.4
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
cat > app/jobs/scheduler.py <<'PY'
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.jobs.weekly_digest import send_weekly_digest

scheduler = BackgroundScheduler(timezone="UTC")
scheduler.add_job(
    send_weekly_digest,
    CronTrigger(day_of_week="mon", hour=9, minute=0),
    id="weekly-digest",
    replace_existing=True,
)
PY
cat > app/main.py <<'PY'
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import get_users
from app.jobs.scheduler import scheduler


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="Acme API", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users() -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]
PY
