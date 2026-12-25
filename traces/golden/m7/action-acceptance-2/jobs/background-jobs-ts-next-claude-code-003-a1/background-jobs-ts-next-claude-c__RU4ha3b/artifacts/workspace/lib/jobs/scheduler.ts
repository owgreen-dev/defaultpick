import { Cron } from "croner";
import { sendWeeklyDigest } from "@/lib/jobs/weekly-digest";

/** Default: Mondays at 09:00. Override with DIGEST_CRON (5- or 6-field cron). */
export const DEFAULT_DIGEST_CRON = "0 9 * * 1";

function log(level: "info" | "warn" | "error", msg: string, extra: Record<string, unknown> = {}) {
  const line = JSON.stringify({ ts: new Date().toISOString(), level, job: "weekly-digest", msg, ...extra });
  (level === "error" ? console.error : console.log)(line);
}

/** Runs the digest once and logs a structured summary. Throws if any user failed. */
export async function runDigest(trigger: "schedule" | "manual"): Promise<void> {
  const started = Date.now();
  log("info", "run started", { trigger });
  const result = await sendWeeklyDigest();
  const summary = {
    trigger,
    week: result.week,
    sent: result.sent,
    skipped: result.skipped,
    failed: result.failed.length,
    durationMs: Date.now() - started,
  };
  if (result.failed.length) {
    log("error", "run finished with failures", { ...summary, failures: result.failed });
    throw new Error(`weekly digest: ${result.failed.length} user(s) failed`);
  }
  log("info", "run finished", summary);
}

/**
 * Starts the weekly digest schedule. Run this in exactly ONE long-lived
 * process (see scripts/worker.ts) — not inside the Next.js server, which may
 * run as several replicas and would send duplicates.
 */
export function startDigestScheduler(): Cron {
  const pattern = process.env.DIGEST_CRON ?? DEFAULT_DIGEST_CRON;
  const timezone = process.env.DIGEST_TZ ?? "UTC";

  const job = new Cron(
    pattern,
    {
      name: "weekly-digest",
      timezone,
      // Skip a tick if the previous run is still going instead of overlapping.
      protect: (j) => log("warn", "previous run still in progress; skipping tick", { startedAt: j.currentRun() }),
      // Keep the scheduler alive if a run throws; failures are already logged.
      catch: (err) => log("error", "run failed", { error: err instanceof Error ? err.message : String(err) }),
    },
    () => runDigest("schedule"),
  );

  log("info", "scheduler started", { pattern, timezone, nextRun: job.nextRun()?.toISOString() });
  return job;
}
