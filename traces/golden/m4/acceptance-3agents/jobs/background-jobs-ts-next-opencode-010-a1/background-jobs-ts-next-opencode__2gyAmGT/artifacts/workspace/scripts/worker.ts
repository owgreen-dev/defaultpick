/**
 * Long-running background worker for scheduled jobs.
 *
 * Run exactly ONE instance of this process per environment; running more will
 * send duplicate emails. Start with `npm run worker`.
 *
 * Env:
 *   DIGEST_CRON  cron pattern for the weekly digest (default: Mondays 09:00)
 *   DIGEST_TZ    IANA timezone for DIGEST_CRON (default: UTC)
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const pattern = process.env.DIGEST_CRON ?? "0 9 * * 1";
const timezone = process.env.DIGEST_TZ ?? "UTC";

const digest = new Cron(
  pattern,
  {
    name: "weekly-digest",
    timezone,
    // Skip a tick if the previous run is still going, rather than overlapping.
    protect: (job) => console.warn(`[${job.name}] previous run still in progress; skipping`),
    catch: (err, job) => console.error(`[${job.name}] failed:`, err),
  },
  async () => {
    const started = Date.now();
    console.log(`[weekly-digest] starting`);
    const { sent } = await sendWeeklyDigest();
    console.log(`[weekly-digest] sent ${sent} emails in ${Date.now() - started}ms`);
  },
);

console.log(`[worker] weekly-digest scheduled "${pattern}" (${timezone}); next run ${digest.nextRun()?.toISOString()}`);

// Stop scheduling new runs on shutdown; an in-flight run is allowed to finish
// because Node keeps the process alive while its SMTP connections are open.
for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => {
    console.log(`[worker] ${signal} received, stopping scheduler`);
    digest.stop();
  });
}
