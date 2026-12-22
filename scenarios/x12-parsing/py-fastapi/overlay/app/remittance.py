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
    raise NotImplementedError("not implemented")
