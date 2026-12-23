"""Invoice PDFs."""

from typing import TypedDict


class InvoiceLine(TypedDict):
    description: str
    quantity: int
    unit_price_cents: int


class Customer(TypedDict):
    name: str
    email: str


class Invoice(TypedDict):
    number: str  # e.g. "INV-2026-0042"
    issued: str  # ISO date, e.g. "2026-12-01"
    currency: str  # ISO 4217 code, e.g. "USD"
    customer: Customer
    lines: list[InvoiceLine]


def render_invoice(invoice: Invoice) -> bytes:
    """Return the invoice as a PDF document (the file's bytes).

    Shows the invoice number, issue date and customer name, one row per line
    (description, quantity, unit price, line total) and the grand total, amounts to two
    decimals. A long invoice continues onto further pages instead of running off the page.
    """
    raise NotImplementedError
