/** One claim payment from an 835 remittance advice. */
export type ClaimPayment = {
  claimId: string; // the provider's claim id (patient control number)
  status: string; // claim status code: 1 processed as primary, 4 denied, 22 reversal, ...
  charged: number; // total charge submitted
  paid: number; // amount the payer paid
};

/** Reads an X12 835 claim payment file and returns its claim payments in file order. */
export async function parse835(text: string): Promise<ClaimPayment[]> {
  throw new Error(`not implemented (${text.length} bytes)`);
}
