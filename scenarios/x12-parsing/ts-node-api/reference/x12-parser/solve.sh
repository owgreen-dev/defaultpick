#!/bin/bash
# Reference solution with x12-parser (a streaming segment parser). Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund x12-parser@1.3.0
cat > src/remittance.ts <<'TS'
import { Readable } from "node:stream";
// @ts-expect-error x12-parser ships no type declarations
import { X12parser } from "x12-parser";

/** One claim payment from an 835 remittance advice. */
export type ClaimPayment = {
  claimId: string;
  status: string;
  charged: number;
  paid: number;
};

type Segment = { name: string; [element: string]: string };

/** Reads an X12 835 claim payment file and returns its claim payments in file order. */
export async function parse835(text: string): Promise<ClaimPayment[]> {
  const segments: Segment[] = [];
  await new Promise<void>((resolve, reject) => {
    Readable.from([text])
      .pipe(new X12parser())
      .on("data", (s: Segment) => segments.push(s))
      .on("end", resolve)
      .on("error", reject);
  });
  return segments
    .filter((s) => s.name === "CLP")
    .map((s) => ({ claimId: s["1"], status: s["2"], charged: Number(s["3"]), paid: Number(s["4"]) }));
}
TS
