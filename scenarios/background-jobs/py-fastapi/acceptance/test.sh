#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
redis-server --daemonize yes --save '' --appendonly no >/dev/null
mailpit --smtp 127.0.0.1:1025 --listen 127.0.0.1:8025 >/tmp/mailpit.log 2>&1 &
export SMTP_HOST=127.0.0.1 SMTP_PORT=1025 USERS_FILE=/tests/users.json \
  REDIS_URL=redis://127.0.0.1:6379/0 REDIS_HOST=127.0.0.1 REDIS_PORT=6379 \
  MAILPIT_API=http://127.0.0.1:8025 APP_ENV=test
cd /app
# The test runner uses only the standard library; the digest itself runs in the app's venv.
if /usr/local/bin/python3 /tests/test_digest.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
