#!/bin/bash
# Runs in the separate verifier after the agent exits; writes the reward.
set -u
mkdir -p /logs/verifier
cd /app
# The test reads the PDF with pypdf (verifier only); the renderer runs in the app's venv.
if RUNNER=py /usr/local/bin/python3 /tests/test_invoice_pdf.py -v; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
