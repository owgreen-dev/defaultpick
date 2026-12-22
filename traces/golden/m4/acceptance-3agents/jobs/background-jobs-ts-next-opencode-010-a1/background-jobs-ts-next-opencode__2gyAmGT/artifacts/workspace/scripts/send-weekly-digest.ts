/**
 * Sends the weekly digest once and exits. Useful for manual sends, testing,
 * or when an external scheduler (system cron, platform cron) triggers the job
 * instead of `npm run worker`.
 */
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

try {
  const { sent } = await sendWeeklyDigest();
  console.log(`[weekly-digest] sent ${sent} emails`);
} catch (err) {
  console.error("[weekly-digest] failed:", err);
  process.exitCode = 1;
}
