import { Cron } from "croner";
import { sendWeeklyDigest } from "./weekly-digest";

export type JobDefinition = {
  name: string;
  /** Cron pattern (croner syntax). */
  schedule: string;
  run: () => Promise<void>;
};

const TIMEZONE = process.env.JOBS_TIMEZONE ?? "UTC";

/** All recurring jobs. Add new ones here. */
export const jobs: JobDefinition[] = [
  {
    name: "weekly-digest",
    // Mondays at 09:00 (override with WEEKLY_DIGEST_CRON).
    schedule: process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * MON",
    run: sendWeeklyDigest,
  },
];

// Survives Next.js dev hot reloads so jobs aren't scheduled twice.
const globalForJobs = globalThis as unknown as { __acmeCronJobs?: Cron[] };

/** Starts every job. Safe to call more than once per process. */
export function startJobs(): Cron[] {
  if (globalForJobs.__acmeCronJobs) return globalForJobs.__acmeCronJobs;

  const started = jobs.map(
    (job) =>
      new Cron(
        job.schedule,
        {
          name: job.name,
          timezone: TIMEZONE,
          protect: (j) => console.warn(`[jobs] ${j.name} still running, skipped this tick`),
          catch: (err, j) => console.error(`[jobs] ${j.name} failed:`, err),
        },
        async () => {
          console.log(`[jobs] running ${job.name}`);
          await job.run();
        },
      ),
  );

  for (const c of started) console.log(`[jobs] scheduled ${c.name}, next run ${c.nextRun()?.toISOString()}`);
  globalForJobs.__acmeCronJobs = started;
  return started;
}

/** Runs a job once by name, outside the schedule. */
export async function runJob(name: string): Promise<void> {
  const job = jobs.find((j) => j.name === name);
  if (!job) throw new Error(`unknown job "${name}". Known: ${jobs.map((j) => j.name).join(", ")}`);
  await job.run();
}
