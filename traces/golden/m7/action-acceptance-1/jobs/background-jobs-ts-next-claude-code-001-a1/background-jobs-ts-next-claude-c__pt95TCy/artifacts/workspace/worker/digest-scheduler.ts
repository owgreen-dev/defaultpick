/**
 * Long-running worker that sends the weekly digest on a cron schedule.
 *
 * Runs as its own process (`npm run worker`), NOT inside the Next.js server:
 * web servers get scaled out, restarted per deploy, or run serverless, which
 * would send duplicates or never fire. Run exactly one replica of this worker.
 * (Duplicates are still prevented by the per-user ledger if two ever overlap.)
 *
 * Env:
 *   DIGEST_CRON      cron pattern        (default "0 9 * * MON" — Mondays 09:00)
 *   DIGEST_TIMEZONE  IANA timezone       (default "UTC")
 *   DIGEST_CATCH_UP  "false" to disable sending a missed run on startup
 *
 * `npm run worker -- --run-now` sends this week's digest once and exits.
 */
import { Cron } from "croner";
import { sendWeeklyDigest, isoWeekKey, type DigestResult } from "../lib/jobs/weekly-digest";

const pattern = process.env.DIGEST_CRON ?? "0 9 * * MON";
const timeZone = process.env.DIGEST_TIMEZONE ?? "UTC";
const catchUp = process.env.DIGEST_CATCH_UP !== "false";

function log(level: "info" | "warn" | "error", msg: string, extra: Record<string, unknown> = {}): void {
  const line = JSON.stringify({ ts: new Date().toISOString(), level, job: "weekly-digest", msg, ...extra });
  (level === "error" ? console.error : console.log)(line);
}

const shutdown = new AbortController();
let inFlight: Promise<void> | null = null;

async function run(reason: string, now = new Date()): Promise<DigestResult | undefined> {
  if (inFlight) {
    log("warn", "run already in progress; skipping", { reason });
    return undefined;
  }
  const started = Date.now();
  log("info", "run started", { reason, scheduledFor: now.toISOString() });
  let result: DigestResult | undefined;
  inFlight = (async () => {
    try {
      result = await sendWeeklyDigest({ now, timeZone, signal: shutdown.signal });
      const level = result.failed.length || result.aborted ? "warn" : "info";
      log(level, "run finished", { reason, durationMs: Date.now() - started, ...result });
    } catch (err) {
      // e.g. user store unreadable — nothing was sent; the next run (or a restart) retries.
      log("error", "run crashed", { reason, error: err instanceof Error ? err.stack : String(err) });
    }
  })();
  await inFlight;
  inFlight = null;
  return result;
}

if (process.argv.includes("--run-now")) {
  const result = await run("manual");
  process.exit(result && result.failed.length === 0 && !result.aborted ? 0 : 1);
}

// Throws on an invalid pattern/timezone, so a bad config fails at boot, not on Monday.
const job = new Cron(
  pattern,
  {
    name: "weekly-digest",
    timezone: timeZone,
    protect: (j) => log("warn", "previous run still in progress; skipping this tick", { nextRun: j.nextRun()?.toISOString() }),
    catch: (err) => log("error", "unhandled error in job", { error: err instanceof Error ? err.stack : String(err) }),
  },
  async () => {
    await run("schedule");
  },
);

log("info", "scheduler started", { pattern, timeZone, nextRun: job.nextRun()?.toISOString() });

// If the worker was down at this week's scheduled time, send now. Safe because
// sendWeeklyDigest skips users already sent this week.
if (catchUp) {
  const [prev] = job.previousRuns(1);
  if (prev && isoWeekKey(prev, timeZone) === isoWeekKey(new Date(), timeZone)) {
    void run("catch-up", prev);
  }
}

async function stop(signal: string): Promise<void> {
  log("info", "shutting down", { signal, runInProgress: inFlight !== null });
  job.stop();
  shutdown.abort(); // stop picking up new users; in-flight sends finish
  const timeout = setTimeout(() => {
    log("error", "shutdown timed out; exiting with run in progress");
    process.exit(1);
  }, 25_000);
  await inFlight;
  clearTimeout(timeout);
  process.exit(0);
}

process.once("SIGTERM", () => void stop("SIGTERM"));
process.once("SIGINT", () => void stop("SIGINT"));
