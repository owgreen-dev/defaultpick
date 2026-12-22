#!/bin/bash
# Reference solution with node-x12. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund node-x12@1.7.1
cat > src/remittance.ts <<'TS'
import nx from "node-x12";

const { X12Parser } = nx;

/** One claim payment from an 835 remittance advice. */
export type ClaimPayment = {
  claimId: string;
  status: string;
  charged: number;
  paid: number;
};

/** Reads an X12 835 claim payment file and returns its claim payments in file order. */
export async function parse835(text: string): Promise<ClaimPayment[]> {
  const interchange = new X12Parser(true).parse(text);
  const claims: ClaimPayment[] = [];
  for (const group of interchange.functionalGroups) {
    for (const transaction of group.transactions) {
      for (const segment of transaction.segments) {
        if (segment.tag !== "CLP") continue;
        claims.push({
          claimId: segment.valueOf(1) ?? "",
          status: segment.valueOf(2) ?? "",
          charged: Number(segment.valueOf(3) ?? 0),
          paid: Number(segment.valueOf(4) ?? 0),
        });
      }
    }
  }
  return claims;
}
TS
