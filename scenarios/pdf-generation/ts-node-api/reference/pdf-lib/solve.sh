#!/bin/bash
# Reference solution with pdf-lib: standard Helvetica (WinAnsi), text placed row by row,
# a new A4 page with the header repeated when the next row would cross the bottom margin.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pdf-lib@1.17.1
cat > src/invoice-pdf.ts <<'TS'
import { PDFDocument, type PDFFont, type PDFPage, PageSizes, StandardFonts } from "pdf-lib";

/** One line of an invoice. */
export type InvoiceLine = {
  description: string;
  quantity: number;
  unitPriceCents: number;
};

export type Invoice = {
  number: string; // e.g. "INV-2026-0042"
  issued: string; // ISO date, e.g. "2026-12-01"
  currency: string; // ISO 4217 code, e.g. "USD"
  customer: { name: string; email: string };
  lines: InvoiceLine[];
};

const money = (cents: number): string =>
  (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const MARGIN = 50;
const ROW = 18;
const SIZE = 10;
// left edge of the description, right edges of the three number columns
const DESC_X = 50;
const RIGHT_EDGES = [345, 440, 545];

/**
 * Returns the invoice as a PDF document (the file's bytes).
 *
 * Shows the invoice number, issue date and customer name, one row per line (description,
 * quantity, unit price, line total) and the grand total, amounts to two decimals. A long
 * invoice continues onto further pages instead of running off the page.
 */
export async function renderInvoice(invoice: Invoice): Promise<Uint8Array> {
  const pdf = await PDFDocument.create();
  pdf.setTitle(`Invoice ${invoice.number}`);
  const regular = await pdf.embedFont(StandardFonts.Helvetica);
  const bold = await pdf.embedFont(StandardFonts.HelveticaBold);
  const cur = invoice.currency;

  let page: PDFPage = pdf.addPage(PageSizes.A4);
  let y = page.getHeight() - MARGIN;

  const row = (cells: string[], font: PDFFont) => {
    if (y - ROW < MARGIN) {
      page = pdf.addPage(PageSizes.A4);
      y = page.getHeight() - MARGIN;
      row(["Description", "Qty", `Unit price (${cur})`, `Line total (${cur})`], bold);
    }
    y -= ROW;
    page.drawText(cells[0], { x: DESC_X, y, size: SIZE, font });
    cells.slice(1).forEach((text, i) => {
      page.drawText(text, { x: RIGHT_EDGES[i] - font.widthOfTextAtSize(text, SIZE), y, size: SIZE, font });
    });
  };

  y -= 18;
  page.drawText(`Invoice ${invoice.number}`, { x: MARGIN, y, size: 18, font: bold });
  y -= 22;
  page.drawText(`Issued: ${invoice.issued}`, { x: MARGIN, y, size: SIZE, font: regular });
  y -= 14;
  page.drawText(`Bill to: ${invoice.customer.name} (${invoice.customer.email})`, {
    x: MARGIN,
    y,
    size: SIZE,
    font: regular,
  });
  y -= 20;

  row(["Description", "Qty", `Unit price (${cur})`, `Line total (${cur})`], bold);
  let total = 0;
  for (const line of invoice.lines) {
    const amount = line.quantity * line.unitPriceCents;
    total += amount;
    row([line.description, String(line.quantity), money(line.unitPriceCents), money(amount)], regular);
  }
  y -= ROW / 2;
  row(["", "", "Total", `${cur} ${money(total)}`], bold);

  return pdf.save();
}
TS
npx tsc --noEmit
