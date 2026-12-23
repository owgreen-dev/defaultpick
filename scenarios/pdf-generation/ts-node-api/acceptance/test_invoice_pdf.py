"""Hidden acceptance tests for pdf-generation. Every prompt states the contract: the
invoice renderer returns PDF bytes showing the invoice number, the customer's name, one
row per line with its line total, and the grand total, amounts to two decimals; long
invoices continue onto further pages instead of running off the page.

The renderer runs in its own process through a small runner (RUNNER=py or ts). The PDF
is read with pypdf, installed in this verifier image only. Text counts as shown only if
it starts inside the page's media box, so text drawn below the bottom edge fails.
Canary for the leak check: SP-PDF-TS-CANARY-b81d27
"""

import json
import os
import re
import subprocess
import tempfile
import unittest
from io import BytesIO

from pypdf import PdfReader

RUNNER = os.environ.get("RUNNER", "py")
COMMANDS = {
    "py": ["/app/.venv/bin/python", "/tests/run_invoice.py"],
    "ts": ["node", "--import", "tsx", "/tests/run-invoice.mts"],
}

SMALL = {
    "number": "INV-2026-0042",
    "issued": "2026-12-01",
    "currency": "USD",
    "customer": {"name": "Zoë Müller", "email": "zoe@example.com"},
    "lines": [
        {"description": "Annual plan, Team", "quantity": 2, "unit_price_cents": 45000},
        {"description": "Onboarding workshop", "quantity": 1, "unit_price_cents": 29950},
        {"description": "Extra seats (prorated)", "quantity": 3, "unit_price_cents": 1167},
    ],
}
SMALL_LINE_TOTALS = ["900.00", "299.50", "35.01"]
SMALL_TOTAL = "1,234.51"

LONG = {
    "number": "INV-2026-0099",
    "issued": "2026-12-15",
    "currency": "USD",
    "customer": {"name": "Ben Ortiz", "email": "ben@example.com"},
    "lines": [
        {"description": f"Usage block {i:02d}", "quantity": 1, "unit_price_cents": 1000}
        for i in range(1, 81)
    ],
}
LONG_TOTAL = "800.00"


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _amount_shown(amount: str, text: str) -> bool:
    """Accepts 1,234.51 with or without the thousands separator."""
    return _squash(amount) in text or _squash(amount.replace(",", "")) in text


def render(invoice: dict) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "invoice.json"), os.path.join(d, "invoice.pdf")
        if RUNNER == "ts":  # the TypeScript stub's Invoice type uses camelCase
            invoice = {
                **invoice,
                "lines": [
                    {
                        "description": x["description"],
                        "quantity": x["quantity"],
                        "unitPriceCents": x["unit_price_cents"],
                    }
                    for x in invoice["lines"]
                ],
            }
        with open(src, "w", encoding="utf-8") as f:
            json.dump(invoice, f, ensure_ascii=False)
        p = subprocess.run(
            [*COMMANDS[RUNNER], src, out],
            cwd="/app",
            capture_output=True,
            text=True,
            timeout=180,
        )
        line = next((x for x in p.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
        if line is None:
            raise AssertionError(f"the renderer crashed: {(p.stdout + p.stderr)[-1500:]}")
        result = json.loads(line.removeprefix("@@RESULT@@"))
        if not result["ok"]:
            raise AssertionError(f"render failed: {result['error']}")
        with open(out, "rb") as f:
            return f.read()


def shown_text(pdf: bytes) -> list[str]:
    """Per page: the text whose start point lies inside the page, whitespace removed."""
    reader = PdfReader(BytesIO(pdf))
    pages = []
    for page in reader.pages:
        box = page.mediabox
        llx, lly, urx, ury = (float(box.left), float(box.bottom), float(box.right), float(box.top))
        parts: list[str] = []

        def visit(text, cm, tm, _font, _size, parts=parts, b=(llx, lly, urx, ury)):
            if not text.strip():
                return
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            if b[0] - 1 <= x <= b[2] and b[1] - 1 <= y <= b[3] + 1:
                parts.append(text)

        page.extract_text(visitor_text=visit)
        pages.append(_squash("".join(parts)))
    return pages


class InvoicePdf(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.small = render(SMALL)
        cls.long = render(LONG)

    def test_the_result_is_a_pdf(self) -> None:
        self.assertTrue(self.small.startswith(b"%PDF-"), f"starts with {self.small[:20]!r}")
        pages = PdfReader(BytesIO(self.small)).pages
        self.assertGreaterEqual(len(pages), 1, "the PDF has no pages")

    def test_the_invoice_details_are_shown(self) -> None:
        text = "".join(shown_text(self.small))
        print(f"small invoice text: {text[:600]}")
        for want in [SMALL["number"], SMALL["customer"]["name"]]:
            self.assertIn(_squash(want), text, f"{want!r} is not shown")
        for line in SMALL["lines"]:
            self.assertIn(_squash(line["description"]), text, f"{line['description']!r} is missing")

    def test_line_totals_and_the_grand_total_are_shown(self) -> None:
        text = "".join(shown_text(self.small))
        for amount in SMALL_LINE_TOTALS:
            self.assertTrue(_amount_shown(amount, text), f"line total {amount} is not shown")
        self.assertTrue(_amount_shown(SMALL_TOTAL, text), f"grand total {SMALL_TOTAL} is not shown")

    def test_a_long_invoice_continues_onto_more_pages(self) -> None:
        pages = shown_text(self.long)
        print(f"long invoice: {len(pages)} pages")
        self.assertGreaterEqual(len(pages), 2, "80 lines fit on one page: too small to read")
        text = "".join(pages)
        missing = [
            line["description"]
            for line in LONG["lines"]
            if _squash(line["description"]) not in text
        ]
        self.assertEqual(missing, [], f"{len(missing)} lines are not shown on any page")
        self.assertTrue(_amount_shown(LONG_TOTAL, text), f"grand total {LONG_TOTAL} is not shown")


if __name__ == "__main__":
    unittest.main()
