import { sendWeeklyDigest } from "./weekly-digest";

/**
 * Registry of recurring jobs. To add one: write it in lib/jobs/<name>.ts,
 * register it here, and add a schedule entry (see README "Recurring jobs").
 */
export const jobs: Record<string, () => Promise<void>> = {
  "weekly-digest": () => sendWeeklyDigest(),
};
