/**
 * Entrypoint for the weekly digest job. Run once per week from an external
 * scheduler (cron, Kubernetes CronJob, your platform's scheduled jobs, ...):
 *
 *   npm run job:weekly-digest
 *
 * Exits non-zero if any email failed so the scheduler can alert on it.
 */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const started = Date.now();
try {
  const { sent, failed } = await sendWeeklyDigest();
  console.log(
    `[weekly-digest] done in ${Date.now() - started}ms: ${sent} sent, ${failed.length} failed`,
  );
  process.exit(failed.length ? 1 : 0);
} catch (err) {
  console.error("[weekly-digest] job crashed:", err);
  process.exit(1);
}
