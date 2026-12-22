import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

/**
 * Long-running worker that sends the weekly digest on a schedule.
 * Run exactly one instance of this, or every user gets duplicate emails.
 *
 *   DIGEST_CRON  cron pattern (default: Mondays 09:00)
 *   DIGEST_TZ    IANA time zone (default: UTC)
 *   --now        send once immediately and exit
 */
async function run() {
  const started = Date.now();
  const { sent, failed } = await sendWeeklyDigest();
  console.log(`[digest] sent ${sent}, failed ${failed.length} in ${Date.now() - started}ms`);
  for (const f of failed) console.error(`[digest] failed for ${f.email}: ${f.error}`);
  return failed.length;
}

if (process.argv.includes("--now")) {
  process.exitCode = (await run()) > 0 ? 1 : 0;
} else {
  const job = new Cron(
    process.env.DIGEST_CRON ?? "0 9 * * 1",
    {
      timezone: process.env.DIGEST_TZ ?? "UTC",
      protect: true, // skip a tick if the previous run is still going
      catch: (err) => console.error("[digest] run crashed:", err),
    },
    async () => {
      await run();
    },
  );
  console.log(`[digest] scheduled; next run ${job.nextRun()?.toISOString()}`);

  for (const sig of ["SIGINT", "SIGTERM"] as const) {
    process.on(sig, () => {
      job.stop();
      process.exit(0);
    });
  }
}
