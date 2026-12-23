#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/postgres/start.sh   # Postgres with the pgvector package (role acme is a superuser)
cd /app
# The test runner uses only the standard library; the search runs in the app's venv.
if RUNNER=py /usr/local/bin/python3 /tests/test_vectors.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
