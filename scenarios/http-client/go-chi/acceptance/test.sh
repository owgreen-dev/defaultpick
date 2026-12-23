#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/fake-rates/start.sh
export GOMODCACHE=/app/.gomodcache GOFLAGS="-modcacherw -buildvcs=false" GOPROXY=off GOTOOLCHAIN=local
cd /app
# The test builds a small program inside the app's module that calls rates.GetRate.
if RUNNER=go python3 /tests/test_rates.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
