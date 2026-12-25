import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

export type JobDefinition = {
  /** Unique name, used in logs and with `npm run job -- <name>`. */
  name: string;
  /** Cron pattern (croner syntax, seconds field optional). Evaluated in WORKER_TIMEZONE. */
  schedule: string;
  run: () => Promise<void>;
};

/** Every background job. Add new jobs here. */
export const jobs: JobDefinition[] = [
  {
    name: "weekly-digest",
    schedule: "0 9 * * MON", // Mondays at 09:00
    run: () => sendWeeklyDigest(),
  },
];
