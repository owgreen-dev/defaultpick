import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

/** Milliseconds until the next Monday 09:00 UTC. */
function msUntilNextRun(now = new Date()): number {
  const next = new Date(now);
  next.setUTCHours(9, 0, 0, 0);
  next.setUTCDate(next.getUTCDate() + ((8 - next.getUTCDay()) % 7));
  if (next <= now) next.setUTCDate(next.getUTCDate() + 7);
  return next.getTime() - now.getTime();
}

function scheduleNext(): void {
  setTimeout(async () => {
    await sendWeeklyDigest().catch((err) => console.error("weekly digest failed", err));
    scheduleNext();
  }, msUntilNextRun());
}

scheduleNext();
console.log("weekly digest scheduler started");
