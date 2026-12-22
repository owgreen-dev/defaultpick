/**
 * Background worker: runs scheduled jobs outside the Next.js server.
 *
 *   npm run worker               # start the scheduler (long-running)
 *   npm run digest:send-now      # send the weekly digest once and exit
 *
 * Run exactly one worker instance — multiple instances would each send the digest.
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

// Default: Mondays at 09:00. Override with DIGEST_CRON / DIGEST_TZ.
const schedule = process.env.DIGEST_CRON ?? "0 9 * * 1";
const timezone = process.env.DIGEST_TZ ?? "UTC";

if (process.argv.includes("--now")) {
  const { failed } = await sendWeeklyDigest();
  process.exit(failed.length ? 1 : 0);
}

const job = new Cron(
  schedule,
  {
    name: "weekly-digest",
    timezone,
    protect: true, // skip a run if the previous one is still in progress
    catch: (err) => console.error("[weekly-digest] job crashed:", err),
  },
  async () => {
    await sendWeeklyDigest();
  },
);

console.log(`[worker] weekly-digest scheduled "${schedule}" (${timezone}); next run ${job.nextRun()?.toISOString()}`);

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    job.stop();
    process.exit(0);
  });
}
