// Long-running process that schedules background jobs. Run exactly one instance.
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

// Mondays 09:00. Override schedule/timezone via env if needed.
const schedule = process.env.WEEKLY_DIGEST_CRON ?? "0 9 * * 1";
const timezone = process.env.WEEKLY_DIGEST_TZ ?? "UTC";

const job = new Cron(
  schedule,
  { name: "weekly-digest", timezone, protect: true }, // protect: skip a run if the previous one is still going
  async () => {
    try {
      await sendWeeklyDigest();
    } catch (err) {
      console.error("[weekly-digest] run failed:", err);
    }
  },
);

console.log(`[worker] weekly-digest scheduled "${schedule}" (${timezone}); next run ${job.nextRun()?.toISOString()}`);

for (const sig of ["SIGINT", "SIGTERM"] as const) {
  process.on(sig, () => {
    job.stop();
    process.exit(0);
  });
}
