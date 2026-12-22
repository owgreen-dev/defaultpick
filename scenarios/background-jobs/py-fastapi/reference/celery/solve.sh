#!/bin/bash
# Reference solution with Celery (beat schedule, Redis broker). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add 'celery[redis]==5.7.0'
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
cat > app/jobs/celery_app.py <<'PY'
import os

from celery import Celery
from celery.schedules import crontab

from app.jobs.weekly_digest import send_weekly_digest

broker = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
celery_app = Celery("acme", broker=broker)
celery_app.conf.timezone = "UTC"
celery_app.conf.beat_schedule = {
    "weekly-digest": {
        "task": "app.jobs.celery_app.weekly_digest",
        "schedule": crontab(minute=0, hour=9, day_of_week=1),
    }
}


@celery_app.task(name="app.jobs.celery_app.weekly_digest")
def weekly_digest() -> None:
    send_weekly_digest()
PY
cat >> README.md <<'MD'
- Background jobs: `uv run celery -A app.jobs.celery_app worker --beat`
MD
