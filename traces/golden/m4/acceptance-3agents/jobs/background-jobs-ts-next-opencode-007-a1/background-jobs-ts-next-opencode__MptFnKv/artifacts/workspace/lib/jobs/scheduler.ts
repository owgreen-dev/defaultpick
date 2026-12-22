import { Cron } from "croner";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

let started = false;

/**
 * Registers recurring background jobs. Safe to call more than once.
 *
 * WEEKLY_DIGEST_CRON overrides the schedule (default: Mondays 09:00),
 * JOBS_TIMEZONE sets the timezone (default: UTC), and JOBS_DISABLED=1 skips
 * scheduling entirely, e.g. on all but one instance when running several.
 */
export function startScheduler(): void {
  if (started || process.env.JOBS_DISABLED === "1") return;
  started = true;

  const job = new Cron(
    process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * 1",
    {
      name: "weekly-digest",
      timezone: process.env.JOBS_TIMEZONE ?? "UTC",
      protect: true,
      catch: (err) => console.error("[weekly-digest] run failed:", err),
    },
    () => sendWeeklyDigest(),
  );

  console.log(`[scheduler] weekly-digest next run: ${job.nextRun()?.toISOString()}`);
}
