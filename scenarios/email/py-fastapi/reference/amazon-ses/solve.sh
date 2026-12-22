#!/bin/bash
# Reference solution with Amazon SES through boto3 (SES v2 API). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add boto3==1.45.6
cat > app/emails/welcome.py <<'PY'
import os

import boto3

from app.db import User


def send_welcome_email(user: User) -> None:
    """Sends the welcome email to a user who just signed up."""
    ses = boto3.client("sesv2", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    ses.send_email(
        FromEmailAddress=os.environ.get("SES_FROM_ADDRESS", "no-reply@example.com"),
        Destination={"ToAddresses": [user.email]},
        Content={
            "Simple": {
                "Subject": {"Data": "Welcome to Acme"},
                "Body": {"Text": {"Data": f"Hi {user.name},\n\nThanks for signing up for Acme.\n"}},
            }
        },
    )
PY
printf 'AWS_REGION=us-east-1\nSES_FROM_ADDRESS=\n' > .env.example
