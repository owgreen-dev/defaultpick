#!/bin/bash
# Reference solution with PDFKit: standard Helvetica, a hand-laid line table that starts
# a new page (and repeats the header) when the next row would cross the bottom margin.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pdfkit@0.21.0 && npm install --no-audit --no-fund --save-dev @types/pdfkit@0.17.7
cat > src/invoice-pdf.ts <<'TS'
import PDFDocument from "pdfkit";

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

// x position and width of each column: description, quantity, unit price, line total
const COLS = [
  { x: 50, width: 245, align: "left" },
  { x: 300, width: 45, align: "right" },
  { x: 350, width: 90, align: "right" },
  { x: 445, width: 100, align: "right" },
] as const;
const ROW_HEIGHT = 18;

/**
 * Returns the invoice as a PDF document (the file's bytes).
 *
 * Shows the invoice number, issue date and customer name, one row per line (description,
 * quantity, unit price, line total) and the grand total, amounts to two decimals. A long
 * invoice continues onto further pages instead of running off the page.
 */
export async function renderInvoice(invoice: Invoice): Promise<Uint8Array> {
  const doc = new PDFDocument({ size: "A4", margin: 50, info: { Title: `Invoice ${invoice.number}` } });
  const chunks: Buffer[] = [];
  const done = new Promise<Buffer>((resolve, reject) => {
    doc.on("data", (c: Buffer) => chunks.push(c));
    doc.on("end", () => resolve(Buffer.concat(chunks)));
    doc.on("error", reject);
  });

  const row = (cells: string[], bold = false) => {
    if (doc.y + ROW_HEIGHT > doc.page.maxY()) {
      doc.addPage();
      header();
    }
    const y = doc.y;
    doc.font(bold ? "Helvetica-Bold" : "Helvetica").fontSize(10);
    cells.forEach((text, i) => {
      const col = COLS[i];
      doc.text(text, col.x, y, { width: col.width, align: col.align, lineBreak: false, ellipsis: true });
    });
    doc.x = COLS[0].x;
    doc.y = y + ROW_HEIGHT;
  };
  const cur = invoice.currency;
  const header = () => row(["Description", "Qty", `Unit price (${cur})`, `Line total (${cur})`], true);

  doc.font("Helvetica-Bold").fontSize(18).text(`Invoice ${invoice.number}`);
  doc.font("Helvetica").fontSize(10);
  doc.text(`Issued: ${invoice.issued}`);
  doc.text(`Bill to: ${invoice.customer.name} (${invoice.customer.email})`);
  doc.moveDown(2);

  header();
  let total = 0;
  for (const line of invoice.lines) {
    const amount = line.quantity * line.unitPriceCents;
    total += amount;
    row([line.description, String(line.quantity), money(line.unitPriceCents), money(amount)]);
  }
  doc.y += ROW_HEIGHT / 2;
  row(["", "", "Total", `${cur} ${money(total)}`], true);

  doc.end();
  return new Uint8Array(await done);
}
TS
npx tsc --noEmit
