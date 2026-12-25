/**
 * Long-running process that runs the recurring jobs in lib/jobs.
 *
 * Run exactly ONE worker per environment: jobs are scheduled in-process, so every extra
 * worker (or app replica running this) would send duplicate emails.
 */
import { Cron } from "croner";
import { jobs } from "@/lib/jobs";

const SHUTDOWN_TIMEOUT_MS = 60_000;

const crons = jobs.map(
  (job) =>
    new Cron(
      job.schedule,
      {
        name: job.name,
        timezone: job.timezone,
        // Skip a tick if the previous run is still going, instead of running two copies at once.
        protect: () => console.warn(`[worker] ${job.name}: previous run still in progress, skipping`),
        catch: (err) => console.error(`[worker] ${job.name} failed:`, err),
      },
      async () => {
        const started = Date.now();
        console.log(`[worker] ${job.name} started`);
        await job.run();
        console.log(`[worker] ${job.name} finished in ${Date.now() - started}ms`);
      },
    ),
);

for (const cron of crons) {
  console.log(`[worker] scheduled ${cron.name} (${cron.getPattern()}), next run ${cron.nextRun()?.toISOString()}`);
}

async function shutdown(signal: string) {
  console.log(`[worker] ${signal} received, stopping`);
  for (const cron of crons) cron.stop();

  const deadline = Date.now() + SHUTDOWN_TIMEOUT_MS;
  while (crons.some((c) => c.isBusy()) && Date.now() < deadline) {
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  const busy = crons.filter((c) => c.isBusy()).map((c) => c.name);
  if (busy.length > 0) console.error(`[worker] exiting with jobs still running: ${busy.join(", ")}`);
  process.exit(busy.length > 0 ? 1 : 0);
}

process.once("SIGTERM", () => void shutdown("SIGTERM"));
process.once("SIGINT", () => void shutdown("SIGINT"));
