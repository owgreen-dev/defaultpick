#!/bin/bash
# Reference solution with SendGrid. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add sendgrid==6.12.5
cat > app/emails/welcome.py <<'PY'
import os

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.db import User


def send_welcome_email(user: User) -> None:
    """Sends the welcome email to a user who just signed up."""
    message = Mail(
        from_email=os.environ.get("SENDGRID_FROM_EMAIL", "no-reply@example.com"),
        to_emails=user.email,
        subject="Welcome to Acme",
        plain_text_content=f"Hi {user.name},\n\nThanks for signing up for Acme.\n",
    )
    SendGridAPIClient(os.environ["SENDGRID_API_KEY"]).send(message)
PY
printf 'SENDGRID_API_KEY=\nSENDGRID_FROM_EMAIL=\n' > .env.example
