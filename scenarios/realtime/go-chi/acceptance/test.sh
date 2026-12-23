#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
export GOMODCACHE=/app/.gomodcache GOFLAGS="-modcacherw -buildvcs=false" GOPROXY=off GOTOOLCHAIN=local
cd /app
# The fixture listens on :8080; PORT is set too in case the app now reads it.
(go build -o /tmp/acme-api . && PORT=8080 exec /tmp/acme-api) >/logs/verifier/app.log 2>&1 &
if APP_URL=http://127.0.0.1:8080 node --test --test-concurrency=1 --test-reporter=spec /tests/live.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
tail -20 /logs/verifier/app.log
