/**
 * CLI entrypoint for the weekly digest job. Meant to be triggered once a week
 * by an external scheduler (cron, Kubernetes CronJob, platform cron, etc.).
 *
 *   npm run job:weekly-digest              # send
 *   npm run job:weekly-digest -- --dry-run # print emails, send nothing
 *
 * Exits non-zero if any email failed, so the scheduler can alert on it.
 */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const dryRun = process.argv.includes("--dry-run");

try {
  const { sent, failed } = await sendWeeklyDigest({ dryRun });
  console.log(`weekly-digest: ${dryRun ? "built" : "sent"} ${sent}, failed ${failed.length}`);
  for (const f of failed) console.error(`weekly-digest: failed to send to ${f.email}: ${f.error}`);
  process.exit(failed.length ? 1 : 0);
} catch (err) {
  console.error("weekly-digest: job crashed", err);
  process.exit(1);
}
