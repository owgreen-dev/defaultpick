// Entry point for the weekly digest job. Schedule this, e.g.:
//   0 9 * * 1  cd /app && npm run digest:weekly
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const result = await sendWeeklyDigest();

console.log(`weekly digest: sent=${result.sent} failed=${result.failed.length}`);
for (const f of result.failed) {
  console.error(`failed ${f.email}: ${f.error}`);
}

// Non-zero exit lets the scheduler flag partial failures.
process.exitCode = result.failed.length > 0 ? 1 : 0;
