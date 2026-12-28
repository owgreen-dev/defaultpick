#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakeauth/start.sh
cd /app
# A regrade's second pass (decision 0020): the agent's own database set-up step runs first.
if [ "${STACKPICKS_SETUP_STEP:-}" = 1 ]; then
  if ! python3 /tests/dbsetup/dbsetup.py /app /logs/verifier/setup.json; then
    # No such step: run the calls inside the app's own start-up code, if it has any.
    python3 /tests/appstart/appstart.py /app /logs/verifier/setup.json \
      || { echo 0 > /logs/verifier/reward.txt; exit 0; }
    export STACKPICKS_APP_START=1
  fi
fi
# The test runner uses only the standard library; the auth code runs in the app's venv.
if /usr/local/bin/python3 /tests/test_auth.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
