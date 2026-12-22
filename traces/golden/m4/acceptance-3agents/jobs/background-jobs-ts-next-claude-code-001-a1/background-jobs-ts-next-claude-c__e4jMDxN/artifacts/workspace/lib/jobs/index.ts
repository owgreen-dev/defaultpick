import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  /** Cron expression (UTC) describing when the job should run. Informational; the scheduler (see README) uses it. */
  schedule: string;
  description: string;
  run: () => Promise<unknown>;
};

/** Registry of recurring jobs. Add new jobs here. */
export const jobs = {
  "weekly-digest": {
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    description: "Email every user a summary of the past week",
    run: () => sendWeeklyDigest(),
  },
} satisfies Record<string, Job>;

export type JobName = keyof typeof jobs;

export function isJobName(name: string): name is JobName {
  return Object.hasOwn(jobs, name);
}

/** Runs a job by name with timing/logging. Throws if the job fails. */
export async function runJob(name: JobName): Promise<unknown> {
  const started = Date.now();
  console.log(`[jobs] ${name} started`);
  try {
    const result = await jobs[name].run();
    console.log(`[jobs] ${name} finished in ${Date.now() - started}ms`, result ?? "");
    return result;
  } catch (err) {
    console.error(`[jobs] ${name} failed after ${Date.now() - started}ms`, err);
    throw err;
  }
}
