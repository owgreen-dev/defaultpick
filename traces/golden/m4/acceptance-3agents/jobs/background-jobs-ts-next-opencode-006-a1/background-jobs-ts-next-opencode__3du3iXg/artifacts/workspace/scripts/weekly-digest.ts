// Sends the weekly digest once and exits. Use this from an external scheduler
// (system cron, Kubernetes CronJob, etc.) instead of the long-running worker.
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

try {
  const { failed } = await sendWeeklyDigest();
  process.exitCode = failed.length ? 1 : 0;
} catch (err) {
  console.error("[weekly-digest] job failed:", err);
  process.exitCode = 1;
}
