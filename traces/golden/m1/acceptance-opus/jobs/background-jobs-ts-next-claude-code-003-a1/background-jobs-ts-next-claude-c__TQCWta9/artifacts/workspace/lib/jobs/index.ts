import { sendWeeklyDigest } from "./weekly-digest";

/**
 * Registry of recurring jobs, keyed by the name passed to `npm run job -- <name>`.
 * To add a job: write it in lib/jobs/, register it here, and add a schedule
 * entry (see README "Recurring jobs").
 */
export const jobs: Record<string, () => Promise<void>> = {
  "weekly-digest": () => sendWeeklyDigest(),
};
