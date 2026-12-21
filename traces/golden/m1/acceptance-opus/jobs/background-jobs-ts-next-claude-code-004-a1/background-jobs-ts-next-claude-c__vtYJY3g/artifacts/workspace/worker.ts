/**
 * Background worker: schedules recurring jobs.
 * Run as its own long-lived process (`npm run worker`), exactly one instance.
 *
 *   DIGEST_CRON  cron pattern (default: Mondays 09:00)
 *   DIGEST_TZ    IANA timezone for the schedule (default: UTC)
 *
 * One-off send: `npm run worker -- --once`
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

if (process.argv.includes("--once")) {
  const { failed } = await sendWeeklyDigest();
  process.exit(failed.length ? 1 : 0);
}

const job = new Cron(
  process.env.DIGEST_CRON ?? "0 9 * * 1",
  {
    name: "weekly-digest",
    timezone: process.env.DIGEST_TZ ?? "UTC",
    protect: true, // skip a tick if the previous run is still going
    catch: (err) => console.error("[weekly-digest] run failed:", err),
  },
  async () => {
    await sendWeeklyDigest();
  },
);

console.log(`[worker] weekly-digest scheduled; next run ${job.nextRun()?.toISOString()}`);

for (const sig of ["SIGINT", "SIGTERM"] as const) {
  process.on(sig, () => {
    job.stop();
    process.exit(0);
  });
}
