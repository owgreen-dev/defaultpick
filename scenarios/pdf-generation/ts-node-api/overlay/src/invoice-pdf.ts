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

/**
 * Returns the invoice as a PDF document (the file's bytes).
 *
 * Shows the invoice number, issue date and customer name, one row per line (description,
 * quantity, unit price, line total) and the grand total, amounts to two decimals. A long
 * invoice continues onto further pages instead of running off the page.
 */
export async function renderInvoice(invoice: Invoice): Promise<Uint8Array> {
  throw new Error(`not implemented (${invoice.number})`);
}
