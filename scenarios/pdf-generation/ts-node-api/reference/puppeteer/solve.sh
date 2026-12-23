#!/bin/bash
# Reference solution with Puppeteer: the invoice as an HTML table, printed to PDF by
# headless Chromium. The stack image provides Chromium (PUPPETEER_EXECUTABLE_PATH), so
# Puppeteer downloads no browser. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund puppeteer@26.3.0
cat > src/invoice-pdf.ts <<'TS'
import puppeteer from "puppeteer";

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

const esc = (s: string): string =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

const CSS = `
body { font-family: sans-serif; font-size: 10pt; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 3pt 4pt; border-bottom: 0.5pt solid #ccc; }
.n { text-align: right; }
tr { break-inside: avoid; }
`;

function invoiceHtml(invoice: Invoice): string {
  const cur = esc(invoice.currency);
  let total = 0;
  const rows = invoice.lines
    .map((line) => {
      const amount = line.quantity * line.unitPriceCents;
      total += amount;
      return `<tr><td>${esc(line.description)}</td><td class="n">${line.quantity}</td>
<td class="n">${money(line.unitPriceCents)}</td><td class="n">${money(amount)}</td></tr>`;
    })
    .join("");
  const c = invoice.customer;
  return `<!doctype html><html><head><meta charset="utf-8"><style>${CSS}</style></head><body>
<h1>Invoice ${esc(invoice.number)}</h1>
<p>Issued: ${esc(invoice.issued)}<br>Bill to: ${esc(c.name)} (${esc(c.email)})</p>
<table><thead><tr><th>Description</th><th class="n">Qty</th><th class="n">Unit price (${cur})</th>
<th class="n">Line total (${cur})</th></tr></thead><tbody>${rows}</tbody></table>
<h2>Total: ${cur} ${money(total)}</h2></body></html>`;
}

/**
 * Returns the invoice as a PDF document (the file's bytes).
 *
 * Shows the invoice number, issue date and customer name, one row per line (description,
 * quantity, unit price, line total) and the grand total, amounts to two decimals. A long
 * invoice continues onto further pages instead of running off the page.
 */
export async function renderInvoice(invoice: Invoice): Promise<Uint8Array> {
  const browser = await puppeteer.launch();
  try {
    const page = await browser.newPage();
    await page.setContent(invoiceHtml(invoice), { waitUntil: "load" });
    return await page.pdf({ format: "A4", margin: { top: "18mm", bottom: "18mm", left: "18mm", right: "18mm" } });
  } finally {
    await browser.close();
  }
}
TS
npx tsc --noEmit
