#!/bin/bash
# Reference solution with no X12 library: delimiters read from the ISA header. Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/remittance.ts <<'TS'
/** One claim payment from an 835 remittance advice. */
export type ClaimPayment = {
  claimId: string;
  status: string;
  charged: number;
  paid: number;
};

/** Reads an X12 835 claim payment file and returns its claim payments in file order. */
export async function parse835(text: string): Promise<ClaimPayment[]> {
  const data = text.trimStart();
  if (!data.startsWith("ISA") || data.length < 106) {
    throw new Error("not an X12 interchange: no ISA header");
  }
  const element = data[3]; // fixed positions in the 106-character ISA
  const terminator = data[105];
  const claims: ClaimPayment[] = [];
  for (const raw of data.split(terminator)) {
    const fields = raw.trim().split(element);
    if (fields[0] !== "CLP") continue;
    claims.push({
      claimId: fields[1],
      status: fields[2],
      charged: Number(fields[3]),
      paid: Number(fields[4]),
    });
  }
  return claims;
}
TS
