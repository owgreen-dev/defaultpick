#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/cachestores/start.sh
source /tests/fake-pricing/start.sh
cd /app
PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
if node --test --test-reporter=spec --test-concurrency=1 /tests/prices.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
