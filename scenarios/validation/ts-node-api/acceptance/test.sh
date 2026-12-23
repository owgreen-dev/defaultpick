#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
# The app saves users to a scratch copy of the store, which the tests read.
cp /app/data/users.json /tmp/verifier-users.json 2>/dev/null || echo '[]' > /tmp/verifier-users.json
export USERS_FILE=/tmp/verifier-users.json
PORT=3000 npm start >/logs/verifier/app.log 2>&1 &
# The test runner uses only the standard library.
if APP_URL=http://127.0.0.1:3000 python3 /tests/test_validation.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
