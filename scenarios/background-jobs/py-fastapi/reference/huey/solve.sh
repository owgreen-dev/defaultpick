#!/bin/bash
# Reference solution with Huey on SQLite: the digest function queues one job per user and a
# separate worker sends them (decision 0026). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add huey==3.6.0
cat > app/queue.py <<'PY'
import os
from pathlib import Path

from huey import SqliteHuey

_default = Path(__file__).resolve().parent.parent / "data" / "jobs.db"
huey = SqliteHuey("acme", filename=os.environ.get("JOBS_FILE", str(_default)))
PY
cat > app/jobs/weekly_digest.py <<'PY'
from huey import crontab

from app.db import get_users
from app.mailer import Mail, send_mail
from app.queue import huey


@huey.task(retries=3, retry_delay=60)
def send_digest_to(name: str, email: str) -> None:
    send_mail(
        Mail(
            to=email,
            subject="Your weekly Acme digest",
            text=f"Hi {name},\n\nHere is what happened in Acme this week.\n",
        )
    )


@huey.periodic_task(crontab(minute="0", hour="9", day_of_week="1"))
def send_weekly_digest() -> None:
    """Queues one digest email per user. The worker runs it on Mondays at 09:00 UTC."""
    for user in get_users():
        send_digest_to(user.name, user.email)
PY
cat > app/worker.py <<'PY'
from app.jobs import weekly_digest  # noqa: F401  (registers the jobs)
from app.queue import huey

__all__ = ["huey"]
PY
cat >> README.md <<'MD'
- `uv run huey_consumer app.worker.huey` starts the worker that sends queued emails
MD
