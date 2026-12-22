#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
echo 0 > /logs/verifier/reward.txt
if ! npx next build > /logs/verifier/next-build.log 2>&1; then
  echo "next build failed:"; tail -40 /logs/verifier/next-build.log
  exit 0
fi
npx next start -H 127.0.0.1 -p 3100 > /logs/verifier/next-start.log 2>&1 &
NEXT_PID=$!
if node --test --test-reporter=spec /tests/i18n.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
fi
kill "$NEXT_PID" 2>/dev/null || true
tail -20 /logs/verifier/next-start.log
