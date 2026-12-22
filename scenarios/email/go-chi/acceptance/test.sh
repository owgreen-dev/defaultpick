#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
source /tests/fakemail/start.sh
export GOMODCACHE=/app/.gomodcache GOFLAGS=-modcacherw GOPROXY=off GOTOOLCHAIN=local
# The checker uses only the standard library; it runs the email code inside the app's module.
if (cd /tests/check && GOFLAGS= go run .); then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
