#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
PORT=3000 npm start > /logs/verifier/app.log 2>&1 &
if APP_URL=http://127.0.0.1:3000 node --test --test-concurrency=1 --test-reporter=spec /tests/live.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
tail -20 /logs/verifier/app.log
