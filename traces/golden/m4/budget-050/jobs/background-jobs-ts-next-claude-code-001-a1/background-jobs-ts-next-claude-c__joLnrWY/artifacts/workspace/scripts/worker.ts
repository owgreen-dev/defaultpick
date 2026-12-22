/**
 * Background worker: runs scheduled jobs. Start with `npm run worker`.
 * Run exactly one instance, or every digest is sent once per instance.
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

// Default: Mondays at 09:00. Override with DIGEST_CRON / DIGEST_TZ.
const schedule = process.env.DIGEST_CRON ?? "0 9 * * 1";
const timezone = process.env.DIGEST_TZ ?? "UTC";

const job = new Cron(
  schedule,
  { name: "weekly-digest", timezone, protect: true },
  async () => {
    try {
      await sendWeeklyDigest();
    } catch (err) {
      console.error("[weekly-digest] run failed:", err);
    }
  },
);

console.log(`[worker] weekly-digest scheduled "${schedule}" (${timezone}); next run ${job.nextRun()?.toISOString()}`);

for (const sig of ["SIGINT", "SIGTERM"] as const) {
  process.on(sig, () => {
    job.stop();
    process.exit(0);
  });
}
