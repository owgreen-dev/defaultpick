/**
 * Background worker for scheduled jobs. Runs as its own long-lived process, separate from Next.js.
 *
 *   npm run worker               # start the scheduler
 *   npm run worker -- --run-now  # send the weekly digest once and exit
 *
 * Run exactly one worker instance, or every user gets one email per instance.
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

// Default: Mondays at 09:00. Override with DIGEST_CRON / DIGEST_TZ.
const DIGEST_CRON = process.env.DIGEST_CRON ?? "0 9 * * 1";
const DIGEST_TZ = process.env.DIGEST_TZ ?? "UTC";

async function runDigest(): Promise<boolean> {
  const started = Date.now();
  console.log("[weekly-digest] starting");
  const { sent, failed } = await sendWeeklyDigest();
  for (const f of failed) console.error(`[weekly-digest] failed for ${f.email}: ${f.error}`);
  console.log(`[weekly-digest] done: ${sent} sent, ${failed.length} failed in ${Date.now() - started}ms`);
  return failed.length === 0;
}

if (process.argv.includes("--run-now")) {
  runDigest()
    .then((ok) => process.exit(ok ? 0 : 1))
    .catch((err) => {
      console.error("[weekly-digest] crashed:", err);
      process.exit(1);
    });
} else {
  const job = new Cron(
    DIGEST_CRON,
    {
      name: "weekly-digest",
      timezone: DIGEST_TZ,
      protect: () => console.warn("[weekly-digest] previous run still in progress, skipping"),
      catch: (err) => console.error("[weekly-digest] crashed:", err),
    },
    async () => {
      await runDigest();
    },
  );
  console.log(`[worker] weekly-digest scheduled "${DIGEST_CRON}" (${DIGEST_TZ}), next run ${job.nextRun()?.toISOString()}`);

  const shutdown = () => {
    console.log("[worker] shutting down");
    job.stop();
    process.exit(0);
  };
  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}
