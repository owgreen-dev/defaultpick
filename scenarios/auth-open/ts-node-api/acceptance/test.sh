#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakeauth/start.sh
cd /app
# A regrade loses the links in node_modules/.bin, which npm scripts need.
python3 /tests/dbsetup/dbsetup.py --relink /app
# A regrade's second pass (decision 0020): the agent's own database set-up step runs first.
if [ "${STACKPICKS_SETUP_STEP:-}" = 1 ]; then
  python3 /tests/dbsetup/dbsetup.py /app /logs/verifier/setup.json \
    || { echo 0 > /logs/verifier/reward.txt; exit 0; }
fi
PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
if PROTECTED_PATH=/users PUBLIC_PATH=/health node --test --test-reporter=spec /tests/protect.test.mjs; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
