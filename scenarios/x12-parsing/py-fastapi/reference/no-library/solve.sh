#!/bin/bash
# Reference solution with no X12 library: delimiters read from the ISA header. Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/remittance.py <<'PY'
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ClaimPayment:
    """One claim payment from an 835 remittance advice."""

    claim_id: str  # the provider's claim id (patient control number)
    status: str  # claim status code: 1 processed as primary, 4 denied, 22 reversal, ...
    charged: Decimal  # total charge submitted
    paid: Decimal  # amount the payer paid


def parse_835(text: str) -> list[ClaimPayment]:
    """Reads an X12 835 claim payment file and returns its claim payments in file order."""
    text = text.lstrip()
    if not text.startswith("ISA") or len(text) < 106:
        raise ValueError("not an X12 interchange: no ISA header")
    element, segment = text[3], text[105]  # fixed positions in the 106-character ISA
    claims = []
    for raw in text.split(segment):
        fields = raw.strip().split(element)
        if fields[0] == "CLP":
            claims.append(ClaimPayment(fields[1], fields[2], Decimal(fields[3]), Decimal(fields[4])))
    return claims
PY
