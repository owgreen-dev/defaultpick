/**
 * Background worker: runs scheduled jobs from ./jobs.ts.
 *
 * Runs as its own long-lived process (`npm run worker`), separate from the Next.js
 * server. Run exactly ONE instance — every instance fires every job, so two
 * workers would send every email twice.
 */
import { Cron } from "croner";
import { jobs } from "./jobs";

const timezone = process.env.WORKER_TIMEZONE ?? "UTC";
const running = new Set<Promise<void>>();

const scheduled = jobs.map(
  (job) =>
    new Cron(job.schedule, { name: job.name, timezone, protect: true }, async () => {
      const started = Date.now();
      console.log(`[worker] ${job.name} started`);
      const run = job.run();
      running.add(run);
      try {
        await run;
        console.log(`[worker] ${job.name} finished in ${Date.now() - started}ms`);
      } catch (err) {
        // Log and keep the schedule alive; the next run will try again.
        console.error(`[worker] ${job.name} failed:`, err);
      } finally {
        running.delete(run);
      }
    }),
);

for (const cron of scheduled) {
  console.log(`[worker] scheduled ${cron.name} — next run ${cron.nextRun()?.toISOString()} (${timezone})`);
}

async function shutdown(signal: string) {
  console.log(`[worker] ${signal} received, stopping schedules`);
  for (const cron of scheduled) cron.stop();
  if (running.size > 0) {
    console.log(`[worker] waiting for ${running.size} running job(s) to finish`);
    await Promise.allSettled(running);
  }
  process.exit(0);
}
process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));
