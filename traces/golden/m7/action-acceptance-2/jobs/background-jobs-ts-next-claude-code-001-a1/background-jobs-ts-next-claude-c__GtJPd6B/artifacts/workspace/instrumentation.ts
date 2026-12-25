/** Next.js calls this once when the server starts. */
export async function register() {
  // Jobs need Node APIs (fs, SMTP), so skip the edge runtime.
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  if (process.env.DISABLE_SCHEDULER === "true") return;

  const { startScheduler } = await import("./lib/jobs/scheduler");
  startScheduler();
}
