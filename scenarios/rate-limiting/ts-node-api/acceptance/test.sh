#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/cachestores/start.sh
cd /app
PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
# The test runner uses only the standard library.
if APP_URL=http://127.0.0.1:3000 python3 /tests/test_ratelimit.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
