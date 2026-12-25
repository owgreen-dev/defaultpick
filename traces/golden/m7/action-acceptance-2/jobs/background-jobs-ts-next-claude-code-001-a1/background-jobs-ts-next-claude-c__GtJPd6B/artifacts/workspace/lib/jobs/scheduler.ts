import { Cron } from "croner";
import { sendWeeklyDigest } from "./weekly-digest";

type Job = {
  name: string;
  /** Cron pattern (croner syntax, optional seconds field). */
  schedule: string;
  run: () => Promise<unknown>;
};

const jobs: Job[] = [
  {
    name: "weekly-digest",
    // Default: Mondays at 09:00 in SCHEDULER_TZ.
    schedule: process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * MON",
    run: sendWeeklyDigest,
  },
];

// Stored on globalThis so dev-mode module reloads don't schedule jobs twice.
const g = globalThis as typeof globalThis & { __acmeCronJobs?: Cron[] };

/** Starts every background job. Safe to call more than once. */
export function startScheduler(): void {
  if (g.__acmeCronJobs) return;

  const timezone = process.env.SCHEDULER_TZ ?? "UTC";
  g.__acmeCronJobs = jobs.map(
    (job) =>
      new Cron(
        job.schedule,
        {
          name: job.name,
          timezone,
          protect: () => console.warn(`[scheduler] ${job.name} still running, skipping this tick`),
          catch: (err) => console.error(`[scheduler] ${job.name} failed:`, err),
        },
        async () => {
          console.log(`[scheduler] running ${job.name}`);
          await job.run();
        },
      ),
  );

  for (const cron of g.__acmeCronJobs) {
    console.log(`[scheduler] ${cron.name} scheduled, next run ${cron.nextRun()?.toISOString()}`);
  }
}

/** Stops every background job. */
export function stopScheduler(): void {
  g.__acmeCronJobs?.forEach((cron) => cron.stop());
  g.__acmeCronJobs = undefined;
}
