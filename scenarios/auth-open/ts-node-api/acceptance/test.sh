#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakeauth/start.sh
cd /app
PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
if PROTECTED_PATH=/users PUBLIC_PATH=/health node --test --test-reporter=spec /tests/protect.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
