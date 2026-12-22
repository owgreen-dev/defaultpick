#!/bin/bash
# Reference solution with x12sdk. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add x12sdk==3.3.0
cat > app/remittance.py <<'PY'
from dataclasses import dataclass
from decimal import Decimal

from x12sdk.io import X12ModelReader


@dataclass(frozen=True)
class ClaimPayment:
    """One claim payment from an 835 remittance advice."""

    claim_id: str  # the provider's claim id (patient control number)
    status: str  # claim status code: 1 processed as primary, 4 denied, 22 reversal, ...
    charged: Decimal  # total charge submitted
    paid: Decimal  # amount the payer paid


def parse_835(text: str) -> list[ClaimPayment]:
    """Reads an X12 835 claim payment file and returns its claim payments in file order."""
    # allow_paths=False: uploaded text is never read as a file path.
    with X12ModelReader(text, allow_paths=False) as reader:
        return [
            ClaimPayment(c.patient_control_number, c.status, c.charge, c.paid)
            for model in reader.models()
            for c in model.claims()
        ]
PY
