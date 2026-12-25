/**
 * Background worker for scheduled jobs. Deploy as a single instance.
 *
 *   npm run worker            # start the weekly digest schedule
 *   npm run digest:send       # send this week's digest now, then exit
 */
import { runDigest, startDigestScheduler } from "@/lib/jobs/scheduler";

if (process.argv.includes("--run-now")) {
  runDigest("manual").then(
    () => process.exit(0),
    () => process.exit(1),
  );
} else {
  const job = startDigestScheduler();

  // Graceful shutdown: stop scheduling, let an in-flight run finish.
  let stopping = false;
  const shutdown = async (signal: string) => {
    if (stopping) return;
    stopping = true;
    job.stop();
    console.log(JSON.stringify({ ts: new Date().toISOString(), level: "info", msg: "shutting down", signal }));
    const deadline = Date.now() + 25_000;
    while (job.isBusy() && Date.now() < deadline) await new Promise((r) => setTimeout(r, 250));
    process.exit(0);
  };
  process.on("SIGTERM", () => void shutdown("SIGTERM"));
  process.on("SIGINT", () => void shutdown("SIGINT"));
}
