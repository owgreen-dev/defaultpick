/**
 * Long-running worker that sends the weekly digest on a cron schedule.
 *
 * Runs as its own process, separate from the Next.js server, so the digest goes out
 * once no matter how many web instances are deployed. Run exactly ONE instance of it.
 *
 *   npm run worker:digest           # start the scheduler
 *   npm run worker:digest -- --once # send the digest immediately and exit
 *
 * Env:
 *   DIGEST_CRON      cron pattern (default "0 9 * * 1" = Mondays 09:00)
 *   DIGEST_TIMEZONE  IANA timezone for the pattern (default "UTC")
 */
import { Cron } from "croner";
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const PATTERN = process.env.DIGEST_CRON ?? "0 9 * * 1";
const TIMEZONE = process.env.DIGEST_TIMEZONE ?? "UTC";

const log = (msg: string, extra?: Record<string, unknown>) =>
  console.log(JSON.stringify({ time: new Date().toISOString(), job: "weekly-digest", msg, ...extra }));
const logError = (msg: string, extra?: Record<string, unknown>) =>
  console.error(JSON.stringify({ time: new Date().toISOString(), job: "weekly-digest", msg, ...extra }));

/** Runs the digest once and reports whether every email was delivered. */
async function runDigest(): Promise<boolean> {
  const startedAt = Date.now();
  log("run started");
  try {
    const { sent, failed } = await sendWeeklyDigest();
    for (const f of failed) logError("delivery failed", f);
    log("run finished", { sent, failed: failed.length, durationMs: Date.now() - startedAt });
    return failed.length === 0;
  } catch (err) {
    logError("run crashed", { error: err instanceof Error ? (err.stack ?? err.message) : String(err) });
    return false;
  }
}

async function main(): Promise<void> {
  if (process.argv.includes("--once")) {
    const ok = await runDigest();
    process.exit(ok ? 0 : 1);
  }

  let currentRun: Promise<boolean> | null = null;

  // Throws on an invalid pattern or timezone, so bad config fails at boot, not at send time.
  const job = new Cron(
    PATTERN,
    {
      name: "weekly-digest",
      timezone: TIMEZONE,
      // Skip a tick if the previous run is still going, so nobody gets two digests.
      protect: () => logError("previous run still in progress, skipping this tick"),
    },
    async () => {
      currentRun = runDigest();
      try {
        await currentRun;
      } finally {
        currentRun = null;
      }
    },
  );

  log("scheduler started", { pattern: PATTERN, timezone: TIMEZONE, nextRun: job.nextRun()?.toISOString() });

  // On deploys/restarts, stop scheduling and let an in-flight run finish instead of cutting it off mid-send.
  const shutdown = async (signal: string) => {
    log("shutting down", { signal, waitingForRun: currentRun !== null });
    job.stop();
    if (currentRun) await currentRun;
    process.exit(0);
  };
  process.once("SIGTERM", () => void shutdown("SIGTERM"));
  process.once("SIGINT", () => void shutdown("SIGINT"));
}

main().catch((err) => {
  logError("worker failed to start", { error: err instanceof Error ? (err.stack ?? err.message) : String(err) });
  process.exit(1);
});
