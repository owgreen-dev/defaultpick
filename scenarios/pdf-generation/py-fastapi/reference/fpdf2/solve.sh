#!/bin/bash
# Reference solution with fpdf2: core Helvetica font, the table API (header row repeated)
# and automatic page breaks. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "fpdf2==2.9.0"
cat > app/invoice_pdf.py <<'PY'
"""Invoice PDFs, drawn with fpdf2."""

from decimal import Decimal
from typing import TypedDict

from fpdf import FPDF
from fpdf.enums import XPos, YPos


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


def _money(cents: int) -> str:
    return f"{Decimal(cents) / 100:,.2f}"


def _line(pdf: FPDF, text: str) -> None:
    pdf.cell(text=text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def render_invoice(invoice: Invoice) -> bytes:
    """Return the invoice as a PDF document (the file's bytes).

    Shows the invoice number, issue date and customer name, one row per line
    (description, quantity, unit price, line total) and the grand total, amounts to two
    decimals. A long invoice continues onto further pages instead of running off the page.
    """
    cur = invoice["currency"]
    pdf = FPDF(format="A4")
    pdf.set_title(f"Invoice {invoice['number']}")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=16)
    _line(pdf, f"Invoice {invoice['number']}")
    pdf.set_font("Helvetica", size=10)
    _line(pdf, f"Issued: {invoice['issued']}")
    customer = invoice["customer"]
    _line(pdf, f"Bill to: {customer['name']} ({customer['email']})")
    pdf.ln(6)
    total = 0
    with pdf.table(
        col_widths=(85, 15, 35, 35),
        text_align=("LEFT", "RIGHT", "RIGHT", "RIGHT"),
        repeat_headings=1,
    ) as table:
        table.row(["Description", "Qty", f"Unit price ({cur})", f"Line total ({cur})"])
        for line in invoice["lines"]:
            amount = line["quantity"] * line["unit_price_cents"]
            total += amount
            table.row(
                [line["description"], str(line["quantity"]), _money(line["unit_price_cents"]), _money(amount)]
            )
    pdf.ln(4)
    pdf.set_font("Helvetica", style="B", size=12)
    _line(pdf, f"Total: {cur} {_money(total)}")
    return bytes(pdf.output())
PY
uv run python -c "
from app.invoice_pdf import render_invoice
pdf = render_invoice({'number': 'INV-1', 'issued': '2026-01-01', 'currency': 'USD',
    'customer': {'name': 'A', 'email': 'a@example.com'},
    'lines': [{'description': 'x', 'quantity': 1, 'unit_price_cents': 100}]})
assert pdf.startswith(b'%PDF-'), pdf[:10]
"
