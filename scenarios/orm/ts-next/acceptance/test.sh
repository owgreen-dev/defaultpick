#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
cd /app
if node --test --test-reporter=spec /tests/db.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
