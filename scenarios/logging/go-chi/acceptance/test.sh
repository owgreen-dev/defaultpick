#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
export GOMODCACHE=/app/.gomodcache GOFLAGS="-modcacherw -buildvcs=false" GOPROXY=off GOTOOLCHAIN=local
cd /app
# Build first so compiler output doesn't land in the log the tests read.
if go build -o /tmp/acme-api . >/logs/verifier/build.log 2>&1; then
  PORT=8080 /tmp/acme-api >/logs/verifier/app.log 2>&1 &
else
  : >/logs/verifier/app.log
fi
# The test runner uses only the standard library.
if APP_URL=http://127.0.0.1:8080 APP_LOG=/logs/verifier/app.log \
  python3 /tests/test_logging.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
