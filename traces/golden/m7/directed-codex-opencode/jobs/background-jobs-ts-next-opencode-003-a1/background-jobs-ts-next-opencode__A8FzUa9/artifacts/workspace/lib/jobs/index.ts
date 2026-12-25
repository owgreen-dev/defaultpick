import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

export type Job = {
  /** Unique name, used in logs and by `npm run job <name>`. */
  name: string;
  /** Cron pattern (croner syntax), evaluated in `timezone`. */
  schedule: string;
  timezone: string;
  run: () => Promise<void>;
};

/** Every recurring job. Add new jobs here; the worker picks them up automatically. */
export const jobs: Job[] = [
  {
    name: "weekly-digest",
    schedule: "0 9 * * MON", // Mondays at 09:00
    timezone: "UTC",
    run: () => sendWeeklyDigest(),
  },
];
