import { sendWeeklyDigest } from "./weekly-digest";

export type JobContext = {
  dryRun: boolean;
};

export type Job = {
  description: string;
  /**
   * Intended schedule (cron syntax, UTC). Documentation only: the app does not
   * schedule itself. Configure your scheduler to run `npm run job -- <name>`.
   */
  schedule: string;
  /** Throw (or reject) to signal failure; the runner exits non-zero. */
  run: (ctx: JobContext) => Promise<void>;
};

/** All recurring jobs. Add new jobs here. */
export const jobs: Record<string, Job> = {
  "weekly-digest": {
    description: "Emails every user a summary of the past week",
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    async run({ dryRun }) {
      const { sent, failed } = await sendWeeklyDigest({ dryRun });
      console.log(`weekly-digest: sent=${sent} failed=${failed.length}`);
      for (const f of failed) console.error(`  failed ${f.email}: ${f.error}`);
      if (failed.length > 0) throw new Error(`${failed.length} digest email(s) failed`);
    },
  },
};
