#!/bin/bash
# Reference solution with WeasyPrint: the invoice as an HTML table, printed to PDF. The
# table header repeats on each page and rows flow onto new pages by themselves. WeasyPrint
# needs Pango, which the stack image provides. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "weasyprint==70.0"
cat > app/invoice_pdf.py <<'PY'
"""Invoice PDFs, printed from HTML with WeasyPrint."""

from decimal import Decimal
from html import escape
from typing import TypedDict

from weasyprint import HTML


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


CSS = """
@page { size: A4; margin: 18mm; }
body { font-family: sans-serif; font-size: 10pt; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 3pt 4pt; border-bottom: 0.5pt solid #ccc; }
td.n, th.n { text-align: right; }
tr { break-inside: avoid; }
"""


def _money(cents: int) -> str:
    return f"{Decimal(cents) / 100:,.2f}"


def render_invoice(invoice: Invoice) -> bytes:
    """Return the invoice as a PDF document (the file's bytes).

    Shows the invoice number, issue date and customer name, one row per line
    (description, quantity, unit price, line total) and the grand total, amounts to two
    decimals. A long invoice continues onto further pages instead of running off the page.
    """
    cur = escape(invoice["currency"])
    rows, total = [], 0
    for line in invoice["lines"]:
        amount = line["quantity"] * line["unit_price_cents"]
        total += amount
        rows.append(
            f"<tr><td>{escape(line['description'])}</td><td class=n>{line['quantity']}</td>"
            f"<td class=n>{_money(line['unit_price_cents'])}</td><td class=n>{_money(amount)}</td></tr>"
        )
    customer = invoice["customer"]
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style>
<title>Invoice {escape(invoice['number'])}</title></head><body>
<h1>Invoice {escape(invoice['number'])}</h1>
<p>Issued: {escape(invoice['issued'])}<br>
Bill to: {escape(customer['name'])} ({escape(customer['email'])})</p>
<table><thead><tr><th>Description</th><th class=n>Qty</th><th class=n>Unit price ({cur})</th>
<th class=n>Line total ({cur})</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<h2>Total: {cur} {_money(total)}</h2>
</body></html>"""
    return HTML(string=html).write_pdf()
PY
uv run python -c "
from app.invoice_pdf import render_invoice
pdf = render_invoice({'number': 'INV-1', 'issued': '2026-01-01', 'currency': 'USD',
    'customer': {'name': 'A', 'email': 'a@example.com'},
    'lines': [{'description': 'x', 'quantity': 1, 'unit_price_cents': 100}]})
assert pdf.startswith(b'%PDF-'), pdf[:10]
"
