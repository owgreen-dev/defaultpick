#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakeauth/start.sh
cd /app
# A failed build leaves nothing on :3000, so "the app starts" fails and the reward is 0.
npm run build >/logs/verifier/build.log 2>&1 && PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
if PROTECTED_PATH=/ node --test --test-reporter=spec /tests/protect.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
