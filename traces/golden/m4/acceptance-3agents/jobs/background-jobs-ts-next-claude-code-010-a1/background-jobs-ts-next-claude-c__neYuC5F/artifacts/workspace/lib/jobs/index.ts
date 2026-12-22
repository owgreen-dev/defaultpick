import { sendWeeklyDigest } from "./weekly-digest";

export type JobContext = { dryRun: boolean };

export type Job = {
  /**
   * Intended schedule (cron syntax, UTC). Documentation only: the app does not
   * schedule itself. Whatever triggers `npm run job <name>` in production
   * (crontab, Kubernetes CronJob, platform scheduler) must use this value.
   */
  schedule: string;
  description: string;
  /** Throw (or return false) to signal failure; the runner exits non-zero. */
  run: (ctx: JobContext) => Promise<boolean>;
};

/** Registry of recurring jobs. Add new jobs here. */
export const jobs: Record<string, Job> = {
  "weekly-digest": {
    schedule: "0 9 * * 1", // Mondays 09:00 UTC
    description: "Email every user a summary of members who joined in the past week",
    run: async ({ dryRun }) => {
      const r = await sendWeeklyDigest({ dryRun });
      if (r.skipped) {
        console.log("weekly-digest: no new members this week, nothing sent");
        return true;
      }
      console.log(`weekly-digest: sent ${r.sent}/${r.recipients}${dryRun ? " (dry run)" : ""}`);
      for (const f of r.failed) console.error(`weekly-digest: failed for ${f.email}: ${f.error}`);
      return r.failed.length === 0;
    },
  },
};
