#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh
source /tests/fakestorage/start.sh
cd /app
# The test runner uses only the standard library; the storage code runs in the app's venv.
if /usr/local/bin/python3 /tests/test_attachments.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
