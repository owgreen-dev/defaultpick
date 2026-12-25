/** Next.js calls this once when the server starts. */
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  if (process.env.DISABLE_CRON === "1") return;

  const { scheduleWeeklyDigest } = await import("./lib/jobs/weekly-digest");
  const job = scheduleWeeklyDigest();
  console.log(`[weekly-digest] scheduled, next run ${job.nextRun()?.toISOString()}`);
}
