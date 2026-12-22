import { sendWeeklyDigest } from "./weekly-digest";

export type Job = {
  description: string;
  /** Intended cron schedule (UTC). Documentation for whoever configures the scheduler. */
  schedule: string;
  /** Throw (or return a result with failures) to signal the run went wrong. */
  run: () => Promise<{ failed?: unknown[] } | void>;
};

/** Every recurring job. Add new jobs here; run them with `npm run job -- <name>`. */
export const jobs: Record<string, Job> = {
  "weekly-digest": {
    description: "Emails every user a summary of the past week",
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    run: sendWeeklyDigest,
  },
};
