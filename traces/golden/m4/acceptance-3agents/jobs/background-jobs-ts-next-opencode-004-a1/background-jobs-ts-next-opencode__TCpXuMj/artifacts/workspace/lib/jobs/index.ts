import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  /** Cron expression (UTC) describing when the job should run. */
  schedule: string;
  run: () => Promise<void>;
};

/** Every recurring job in the app. Add new jobs here. */
export const jobs = {
  "weekly-digest": { schedule: "0 9 * * 1", run: () => sendWeeklyDigest() }, // Mondays 09:00 UTC
} satisfies Record<string, Job>;

export type JobName = keyof typeof jobs;

export function getJob(name: string): Job | undefined {
  return Object.hasOwn(jobs, name) ? jobs[name as JobName] : undefined;
}
