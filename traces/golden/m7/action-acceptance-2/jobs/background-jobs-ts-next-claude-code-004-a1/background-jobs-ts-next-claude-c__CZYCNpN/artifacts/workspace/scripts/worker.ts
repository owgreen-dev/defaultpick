/**
 * Background job worker. Runs scheduled jobs outside the Next.js server.
 *
 * Run exactly ONE instance of this process per environment. Each instance
 * schedules its own jobs, so two workers would send every digest twice.
 *
 * Env:
 *   WEEKLY_DIGEST_CRON  cron pattern (default "0 9 * * 1" = Mondays 09:00)
 *   WEEKLY_DIGEST_TZ    IANA timezone for the pattern (default "UTC")
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const pattern = process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * 1";
const timezone = process.env.WEEKLY_DIGEST_TZ ?? "UTC";

const weeklyDigest = new Cron(
  pattern,
  {
    name: "weekly-digest",
    timezone,
    // Skip a run if the previous one is still in progress.
    protect: (job) => console.warn(`[worker] ${job.name} still running, skipping overlapping run`),
    // Log job errors without crashing the worker, so later runs still happen.
    catch: (err, job) => console.error(`[worker] ${job.name} failed:`, err),
  },
  async () => {
    await sendWeeklyDigest();
  },
);

console.log(
  `[worker] weekly-digest scheduled "${pattern}" (${timezone}); next run ${weeklyDigest.nextRun()?.toISOString()}`,
);

function shutdown(signal: string) {
  console.log(`[worker] ${signal} received, stopping`);
  weeklyDigest.stop();
  process.exit(0);
}
process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
