#!/bin/bash
# Reference solution with Resend. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add resend==2.60.0
cat > app/emails/welcome.py <<'PY'
import os

import resend

from app.db import User


def send_welcome_email(user: User) -> None:
    """Sends the welcome email to a user who just signed up."""
    resend.api_key = os.environ["RESEND_API_KEY"]
    resend.Emails.send(
        {
            "from": os.environ.get("EMAIL_FROM", "Acme <no-reply@example.com>"),
            "to": [user.email],
            "subject": "Welcome to Acme",
            "text": f"Hi {user.name},\n\nThanks for signing up for Acme.\n",
        }
    )
PY
printf 'RESEND_API_KEY=\nEMAIL_FROM="Acme <no-reply@example.com>"\n' > .env.example
