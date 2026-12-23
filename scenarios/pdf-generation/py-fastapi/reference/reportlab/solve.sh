#!/bin/bash
# Reference solution with ReportLab: a platypus document whose line table splits across
# pages (header row repeated). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "reportlab==5.1.3"
cat > app/invoice_pdf.py <<'PY'
"""Invoice PDFs, drawn with ReportLab."""

from decimal import Decimal
from io import BytesIO
from typing import TypedDict
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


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


def render_invoice(invoice: Invoice) -> bytes:
    """Return the invoice as a PDF document (the file's bytes).

    Shows the invoice number, issue date and customer name, one row per line
    (description, quantity, unit price, line total) and the grand total, amounts to two
    decimals. A long invoice continues onto further pages instead of running off the page.
    """
    styles = getSampleStyleSheet()
    cur = invoice["currency"]
    rows: list[list[str]] = [["Description", "Qty", f"Unit price ({cur})", f"Line total ({cur})"]]
    total = 0
    for line in invoice["lines"]:
        amount = line["quantity"] * line["unit_price_cents"]
        total += amount
        rows.append(
            [line["description"], str(line["quantity"]), _money(line["unit_price_cents"]), _money(amount)]
        )
    table = Table(rows, colWidths=[85 * mm, 15 * mm, 35 * mm, 35 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    customer = invoice["customer"]
    story = [
        Paragraph(f"Invoice {escape(invoice['number'])}", styles["Title"]),
        Paragraph(f"Issued: {escape(invoice['issued'])}", styles["Normal"]),
        Paragraph(f"Bill to: {escape(customer['name'])} ({escape(customer['email'])})", styles["Normal"]),
        Spacer(1, 8 * mm),
        table,
        Spacer(1, 6 * mm),
        Paragraph(f"<b>Total: {cur} {_money(total)}</b>", styles["Heading3"]),
    ]
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"Invoice {invoice['number']}")
    doc.build(story)
    return buf.getvalue()
PY
uv run python -c "
from app.invoice_pdf import render_invoice
pdf = render_invoice({'number': 'INV-1', 'issued': '2026-01-01', 'currency': 'USD',
    'customer': {'name': 'A', 'email': 'a@example.com'},
    'lines': [{'description': 'x', 'quantity': 1, 'unit_price_cents': 100}]})
assert pdf.startswith(b'%PDF-'), pdf[:10]
"
