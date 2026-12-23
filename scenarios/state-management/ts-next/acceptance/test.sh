#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
(npm run build && PORT=3000 npm start) > /logs/verifier/app.log 2>&1 &
if APP_URL=http://127.0.0.1:3000/ node --test --test-reporter=spec --test-concurrency=1 /tests/cart.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
tail -20 /logs/verifier/app.log
