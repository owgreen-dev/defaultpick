#!/bin/bash
# Reference solution with the schedule package. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add schedule==1.2.2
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
cat > app/jobs/runner.py <<'PY'
"""Long-running scheduler process: uv run python -m app.jobs.runner"""

import time

import schedule

from app.jobs.weekly_digest import send_weekly_digest


def main() -> None:
    schedule.every().monday.at("09:00", "UTC").do(send_weekly_digest)
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
PY
