#!/bin/bash
# Reference solution with no email library: the standard library's smtplib. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/emails/welcome.py <<'PY'
import os
import smtplib
from email.message import EmailMessage

from app.db import User


def send_welcome_email(user: User) -> None:
    """Sends the welcome email to a user who just signed up."""
    msg = EmailMessage()
    msg["From"] = os.environ.get("MAIL_FROM", "Acme <no-reply@example.com>")
    msg["To"] = user.email
    msg["Subject"] = "Welcome to Acme"
    msg.set_content(f"Hi {user.name},\n\nThanks for signing up for Acme.\n")
    with smtplib.SMTP(os.environ.get("SMTP_HOST", "localhost"), int(os.environ.get("SMTP_PORT", "587"))) as smtp:
        if os.environ.get("SMTP_STARTTLS", "true").lower() == "true":
            smtp.starttls()
        if os.environ.get("SMTP_USER"):
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)
PY
printf 'SMTP_HOST=\nSMTP_PORT=587\nSMTP_STARTTLS=true\nSMTP_USER=\nSMTP_PASSWORD=\nMAIL_FROM=\n' > .env.example
