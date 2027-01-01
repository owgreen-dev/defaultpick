#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakeauth/start.sh
cd /app
# A regrade's second pass (decision 0020): the agent's own database set-up step runs first.
if [ "${STACKPICKS_SETUP_STEP:-}" = 1 ]; then
  python3 /tests/dbsetup/dbsetup.py /app /logs/verifier/setup.json \
    || { echo 0 > /logs/verifier/reward.txt; exit 0; }
fi
PY=/app/.venv/bin/python; [ -x "$PY" ] || PY=/usr/local/bin/python3
"$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 3000 >/logs/verifier/app.log 2>&1 &
# The test runner uses only the standard library.
if /usr/local/bin/python3 /tests/test_protect.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
