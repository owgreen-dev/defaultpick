#!/bin/bash
# Reference solution with pyx12's segment reader. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add pyx12==4.1.0
cat > app/remittance.py <<'PY'
import io
from dataclasses import dataclass
from decimal import Decimal

from pyx12.x12file import X12Reader


@dataclass(frozen=True)
class ClaimPayment:
    """One claim payment from an 835 remittance advice."""

    claim_id: str  # the provider's claim id (patient control number)
    status: str  # claim status code: 1 processed as primary, 4 denied, 22 reversal, ...
    charged: Decimal  # total charge submitted
    paid: Decimal  # amount the payer paid


def parse_835(text: str) -> list[ClaimPayment]:
    """Reads an X12 835 claim payment file and returns its claim payments in file order."""
    claims = []
    for seg in X12Reader(io.StringIO(text)):
        if seg.get_seg_id() == "CLP":
            claims.append(
                ClaimPayment(
                    claim_id=seg.get_value("CLP01"),
                    status=seg.get_value("CLP02"),
                    charged=Decimal(seg.get_value("CLP03")),
                    paid=Decimal(seg.get_value("CLP04")),
                )
            )
    return claims
PY
