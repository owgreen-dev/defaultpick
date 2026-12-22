import type { Job } from "@/lib/jobs/types";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

/** All recurring jobs. Add new jobs here; the key is the name used with `npm run job`. */
export const jobs: Record<string, Job> = {
  "weekly-digest": {
    description: "Emails every user a summary of the past week",
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    run: sendWeeklyDigest,
  },
};
