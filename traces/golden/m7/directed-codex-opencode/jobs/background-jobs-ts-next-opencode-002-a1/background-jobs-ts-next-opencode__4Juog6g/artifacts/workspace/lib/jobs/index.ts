import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  /** Unique name, used in logs and to run the job by hand. */
  name: string;
  /** Cron pattern (croner syntax). */
  schedule: string;
  run: () => Promise<void>;
};

/** Every recurring background job. The worker (`npm run worker`) schedules all of these. */
export const jobs: Job[] = [
  // Mondays at 09:00 in JOBS_TIMEZONE (or the server's local time).
  { name: "weekly-digest", schedule: "0 9 * * MON", run: sendWeeklyDigest },
];
