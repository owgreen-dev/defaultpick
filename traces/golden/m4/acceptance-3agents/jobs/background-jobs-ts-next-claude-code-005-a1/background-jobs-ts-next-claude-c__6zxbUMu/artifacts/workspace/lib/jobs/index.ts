import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  name: string;
  /** 5-field cron expression, evaluated in UTC. */
  schedule: string;
  run: () => Promise<void>;
};

/** Every recurring job in the app. Add new jobs here. */
export const jobs: Job[] = [
  {
    name: "weekly-digest",
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    run: () => sendWeeklyDigest(),
  },
];

export function findJob(name: string): Job | undefined {
  return jobs.find((j) => j.name === name);
}
