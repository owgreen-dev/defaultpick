#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
# The app's own Vite config is used, so plugins the agent added apply.
npx vite --host 127.0.0.1 --port 5179 --strictPort > /logs/verifier/app.log 2>&1 &
APP_PID=$!
if APP_URL=http://127.0.0.1:5179/ node --test --test-reporter=spec --test-concurrency=1 /tests/cart.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
kill "$APP_PID" 2>/dev/null || true
tail -20 /logs/verifier/app.log
