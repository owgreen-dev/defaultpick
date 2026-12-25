/** Next.js calls this once when the server starts. */
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  if (process.env.DISABLE_JOBS === "1") return;

  const { startJobs } = await import("./lib/jobs");
  startJobs();
}
