#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/cachestores/start.sh
source /tests/fake-pricing/start.sh
cd /app
PY=/app/.venv/bin/python; [ -x "$PY" ] || PY=/usr/local/bin/python3
"$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 3000 >/logs/verifier/app.log 2>&1 &
# The test runner uses only the standard library.
if /usr/local/bin/python3 /tests/test_prices.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
