/**
 * Entry point for the weekly digest job. Meant to be run by an external
 * scheduler (cron, Kubernetes CronJob, your host's scheduled tasks, etc.),
 * once a week:
 *
 *   npm run job:weekly-digest              # send for real
 *   npm run job:weekly-digest -- --dry-run # print emails, send nothing
 *
 * Exits non-zero if any email failed, so the scheduler can alert on it.
 */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const dryRun = process.argv.includes("--dry-run");

try {
  const { sent, failed } = await sendWeeklyDigest({ dryRun });
  console.log(`Weekly digest: ${sent} ${dryRun ? "built (dry run)" : "sent"}, ${failed.length} failed.`);
  for (const f of failed) console.error(`  failed: ${f.email} — ${f.error}`);
  process.exit(failed.length > 0 ? 1 : 0);
} catch (err) {
  console.error("Weekly digest job crashed:", err);
  process.exit(1);
}
