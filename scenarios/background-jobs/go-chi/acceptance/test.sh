#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
redis-server --daemonize yes --save '' --appendonly no >/dev/null
mailpit --smtp 127.0.0.1:1025 --listen 127.0.0.1:8025 >/tmp/mailpit.log 2>&1 &
export SMTP_HOST=127.0.0.1 SMTP_PORT=1025 USERS_FILE=/tests/users.json \
  REDIS_URL=redis://127.0.0.1:6379/0 REDIS_ADDR=127.0.0.1:6379 \
  MAILPIT_API=http://127.0.0.1:8025 APP_ENV=test \
  GOMODCACHE=/app/.gomodcache GOFLAGS=-modcacherw GOPROXY=off GOTOOLCHAIN=local
# The checker uses only the standard library; it runs the digest inside the app's module.
if (cd /tests/check && GOFLAGS= go run .); then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
