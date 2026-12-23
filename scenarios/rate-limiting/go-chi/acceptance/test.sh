#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/cachestores/start.sh
export GOMODCACHE=/app/.gomodcache GOFLAGS="-modcacherw -buildvcs=false" GOPROXY=off GOTOOLCHAIN=local
cd /app
# The fixture listens on :8080; PORT is set too in case the app now reads it.
(go build -o /tmp/acme-api . && PORT=8080 exec /tmp/acme-api) >/logs/verifier/app.log 2>&1 &
# The test runner uses only the standard library.
if APP_URL=http://127.0.0.1:8080 python3 /tests/test_ratelimit.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
