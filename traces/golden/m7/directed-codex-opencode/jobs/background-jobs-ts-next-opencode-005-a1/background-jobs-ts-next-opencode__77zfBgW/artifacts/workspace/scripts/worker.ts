// Background job scheduler. Runs as its own long-lived process (`npm run worker`),
// separate from the Next.js server, so scheduled jobs fire exactly once no matter
// how many web instances are running. Run exactly ONE worker per environment.
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

// Mondays at 09:00. Override with WEEKLY_DIGEST_CRON / CRON_TIMEZONE.
const schedule = process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * MON";
const timezone = process.env.CRON_TIMEZONE ?? "UTC";

const jobs = [
  new Cron(
    schedule,
    {
      name: "weekly-digest",
      timezone,
      protect: true, // skip a run if the previous one is still going
      catch: (err) => console.error("[worker] weekly-digest failed:", err),
    },
    () => sendWeeklyDigest(),
  ),
];

for (const job of jobs) {
  console.log(`[worker] ${job.name}: "${job.getPattern()}" (${timezone}), next run ${job.nextRun()?.toISOString()}`);
}

// On deploy/restart, stop scheduling new runs but let an in-progress send finish.
function shutdown(signal: string) {
  console.log(`[worker] ${signal} received, stopping`);
  for (const job of jobs) job.stop();
  const wait = setInterval(() => {
    if (jobs.some((job) => job.isBusy())) return;
    clearInterval(wait);
    process.exit(0);
  }, 500);
}
process.on("SIGINT", () => shutdown("SIGINT"));
process.on("SIGTERM", () => shutdown("SIGTERM"));
