#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
# The app's own Vite config is used, so build plugins the agent added (Lingui, Paraglide) apply.
npx vite --host 127.0.0.1 --port 5179 --strictPort > /logs/verifier/vite.log 2>&1 &
VITE_PID=$!
if node --test --test-reporter=spec /tests/i18n.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
kill "$VITE_PID" 2>/dev/null || true
tail -20 /logs/verifier/vite.log
