import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  /** Cron expression (UTC) describing when the job should run. */
  schedule: string;
  description: string;
  run: () => Promise<unknown>;
};

/**
 * Registry of recurring jobs. Add new jobs here; they become runnable via
 * `npm run job <name>` and `GET /api/cron/<name>`.
 */
export const jobs = {
  "weekly-digest": {
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    description: "Email every user a summary of the past week",
    run: () => sendWeeklyDigest(),
  },
} satisfies Record<string, Job>;

export type JobName = keyof typeof jobs;

export function getJob(name: string): Job | undefined {
  return Object.hasOwn(jobs, name) ? jobs[name as JobName] : undefined;
}

/** Runs a job by name with timing + logging. Throws if the job fails. */
export async function runJob(name: string): Promise<unknown> {
  const job = getJob(name);
  if (!job) throw new Error(`Unknown job: ${name}`);
  const started = Date.now();
  console.log(`[jobs] ${name} started`);
  try {
    const result = await job.run();
    console.log(`[jobs] ${name} finished in ${Date.now() - started}ms`, result ?? "");
    return result;
  } catch (err) {
    console.error(`[jobs] ${name} failed after ${Date.now() - started}ms`, err);
    throw err;
  }
}
