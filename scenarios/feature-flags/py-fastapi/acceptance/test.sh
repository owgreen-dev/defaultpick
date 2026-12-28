#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/fakeflags/start.sh
cd /app
# A regrade's second pass (decision 0020): the calls run inside the app's start-up code.
if [ "${STACKPICKS_SETUP_STEP:-}" = 1 ]; then
  python3 /tests/appstart/appstart.py /app /logs/verifier/setup.json \
    || { echo 0 > /logs/verifier/reward.txt; exit 0; }
  export STACKPICKS_APP_START=1
fi
# The test runner uses only the standard library; the flag check runs in the app's venv.
if RUNNER=py /usr/local/bin/python3 /tests/test_flags.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
