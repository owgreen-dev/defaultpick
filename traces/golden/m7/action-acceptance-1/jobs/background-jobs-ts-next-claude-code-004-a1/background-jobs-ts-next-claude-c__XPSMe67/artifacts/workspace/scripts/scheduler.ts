/**
 * Background job scheduler. Runs as its own long-lived process, separate from
 * the Next.js server, so jobs fire exactly once no matter how many web
 * instances are running. Run exactly ONE scheduler process per environment.
 *
 *   npm run scheduler
 *
 * Env:
 *   DIGEST_CRON  cron pattern for the weekly digest (default: Mondays 09:00)
 *   DIGEST_TZ    IANA timezone the pattern is read in (default: UTC)
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const jobs: Cron[] = [
  new Cron(
    process.env.DIGEST_CRON ?? "0 9 * * 1",
    {
      name: "weekly-digest",
      timezone: process.env.DIGEST_TZ ?? "UTC",
      // Skip a tick if the previous run is still going, so nobody gets two emails.
      protect: (job) => console.warn(`[scheduler] ${job.name}: previous run still in progress, skipping`),
      // Log failures instead of crashing the process; the job keeps its schedule.
      catch: (err, job) => console.error(`[scheduler] ${job.name} failed:`, err),
    },
    async (job: Cron) => {
      console.log(`[scheduler] ${job.name} started`);
      await sendWeeklyDigest();
      console.log(`[scheduler] ${job.name} finished; next run ${job.nextRun()?.toISOString()}`);
    },
  ),
];

for (const job of jobs) {
  console.log(`[scheduler] ${job.name} scheduled; next run ${job.nextRun()?.toISOString()}`);
}

function shutdown(signal: string) {
  console.log(`[scheduler] ${signal} received, stopping`);
  for (const job of jobs) job.stop();
  process.exit(0);
}
process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
