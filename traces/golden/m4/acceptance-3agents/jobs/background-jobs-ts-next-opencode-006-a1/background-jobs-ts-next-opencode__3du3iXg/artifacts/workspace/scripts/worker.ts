// Long-running process that schedules background jobs.
// Run exactly ONE instance, otherwise every instance sends its own digest.
import { Cron } from "croner";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

const pattern = process.env.DIGEST_CRON ?? "0 9 * * MON"; // Mondays 09:00
const timezone = process.env.DIGEST_TZ ?? "UTC";

const job = new Cron(
  pattern,
  {
    name: "weekly-digest",
    timezone,
    protect: () => console.warn("[worker] weekly-digest still running; skipping this tick"),
    catch: (err) => console.error("[worker] weekly-digest failed:", err),
  },
  async () => {
    await sendWeeklyDigest();
  },
);

console.log(`[worker] weekly-digest scheduled "${pattern}" (${timezone}); next run ${job.nextRun()?.toISOString()}`);

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    console.log(`[worker] ${signal} received, stopping`);
    job.stop();
  });
}
