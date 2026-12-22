import { sendWeeklyDigest } from "./weekly-digest";

/**
 * Registry of recurring jobs, keyed by the name used on the command line
 * (`npm run job -- <name>`). To add a job: write it in lib/jobs/, register it
 * here, and add a schedule entry for it (see README "Recurring jobs").
 */
export const jobs: Record<string, () => Promise<void>> = {
  "weekly-digest": () => sendWeeklyDigest(),
};
