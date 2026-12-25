import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

if (process.argv.includes("--once")) {
  await sendWeeklyDigest();
} else {
  const job = new Cron("0 9 * * MON", { timezone: "UTC", protect: true }, async () => {
    try {
      await sendWeeklyDigest();
    } catch (error) {
      console.error("Weekly digest run failed", error);
    }
  });

  console.info("Next weekly digest", job.nextRun()?.toISOString());
  // Stop scheduling and let outstanding SMTP operations finish.
  process.once("SIGTERM", () => job.stop());
  process.once("SIGINT", () => job.stop());
}
