// Loaded with `node --import tsx` from /app. Parses the 835 file in argv[2] with the app's
// parse835() and prints the claim payments as JSON (claimId, status, charged, paid).
import { readFileSync } from "node:fs";

const mod = await import("/app/src/remittance.ts");
const claims = await mod.parse835(readFileSync(process.argv[2], "utf8"));
const rows = (claims as Record<string, unknown>[]).map((c) => ({
  claimId: c.claimId == null ? null : String(c.claimId),
  status: c.status == null ? null : String(c.status),
  charged: c.charged == null ? null : String(c.charged),
  paid: c.paid == null ? null : String(c.paid),
}));
console.log(`@@RESULT@@${JSON.stringify(rows)}`);
process.exit(0);
