import { Cron, scheduledJobs } from "croner";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

const WEEKLY_DIGEST = "weekly-digest";

/** Starts background jobs. Safe to call more than once. */
export function startJobs(): void {
  if (scheduledJobs.some((job) => job.name === WEEKLY_DIGEST)) return;

  // Mondays at 09:00 UTC.
  new Cron(
    "0 9 * * 1",
    {
      name: WEEKLY_DIGEST,
      timezone: "UTC",
      protect: true,
      catch: (err) => console.error("[weekly-digest] run failed:", err),
    },
    () => sendWeeklyDigest(),
  );
}
