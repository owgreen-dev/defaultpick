/**
 * Background job scheduler. Runs as its own long-lived process, separate from
 * the Next.js server: `npm run scheduler`.
 *
 * Run exactly ONE instance of this process per environment. Each instance
 * schedules every job independently, so two instances means every user gets
 * the weekly digest twice.
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

// Cron patterns are evaluated in UTC so the send time doesn't depend on the
// host's timezone or shift with daylight saving.
const TIMEZONE = "UTC";

type Job = { name: string; pattern: string; run: () => Promise<void> };

const jobs: Job[] = [
  // Mondays at 09:00 UTC.
  { name: "weekly-digest", pattern: "0 9 * * MON", run: sendWeeklyDigest },
];

const scheduled = jobs.map(
  (job) =>
    new Cron(
      job.pattern,
      {
        name: job.name,
        timezone: TIMEZONE,
        // Skip a tick if the previous run is still going, instead of overlapping.
        protect: () => console.warn(`[scheduler] ${job.name}: previous run still in progress, skipping`),
        // Log failures; the job keeps its schedule and runs again next time.
        catch: (err) => console.error(`[scheduler] ${job.name} failed:`, err),
      },
      async () => {
        const started = Date.now();
        console.log(`[scheduler] ${job.name}: started`);
        await job.run();
        console.log(`[scheduler] ${job.name}: finished in ${Date.now() - started}ms`);
      },
    ),
);

for (const cron of scheduled) {
  console.log(`[scheduler] ${cron.name}: next run ${cron.nextRun()?.toISOString()}`);
}

function shutdown(signal: string) {
  console.log(`[scheduler] ${signal} received, stopping`);
  for (const cron of scheduled) cron.stop();
  // stop() only cancels future runs. Let a run in progress finish so a digest
  // isn't cut off halfway through the user list.
  const wait = setInterval(() => {
    if (scheduled.every((cron) => !cron.isBusy())) {
      clearInterval(wait);
      process.exit(0);
    }
  }, 500);
}
process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
