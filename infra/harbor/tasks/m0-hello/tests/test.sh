#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
if pytest /tests/test_outputs.py -rA; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
