import { Cron } from "croner";
import { sendWeeklyDigest } from "./weekly-digest";

type Job = { name: string; schedule: string; run: () => Promise<void> };

/** Every recurring job in the app. Add new ones here. */
export const jobs: Job[] = [
  // Mondays at 09:00 in JOBS_TIMEZONE.
  { name: "weekly-digest", schedule: "0 9 * * 1", run: () => sendWeeklyDigest() },
];

// Survives Next.js dev reloads so jobs aren't scheduled twice in one process.
const state = globalThis as typeof globalThis & { __acmeCrons?: Cron[] };

/** Schedules every job once per process. */
export function startJobs(): void {
  if (state.__acmeCrons) return;
  const timezone = process.env.JOBS_TIMEZONE ?? "UTC";
  state.__acmeCrons = jobs.map(
    (job) =>
      new Cron(
        job.schedule,
        {
          name: job.name,
          timezone,
          protect: true, // skip a tick if the previous run is still going
          catch: (err) => console.error(`[jobs] ${job.name} failed:`, err),
        },
        job.run,
      ),
  );
  for (const c of state.__acmeCrons) console.log(`[jobs] ${c.name} scheduled, next run ${c.nextRun()?.toISOString()}`);
}
