import { Cron } from "croner";
import { jobs } from "@/lib/jobs";

const timezone = process.env.JOBS_TIMEZONE || undefined;

/** `npm run job -- <name>` runs one job immediately and exits. */
async function runOnce(name: string): Promise<void> {
  const job = jobs.find((j) => j.name === name);
  if (!job) {
    console.error(`Unknown job "${name}". Available: ${jobs.map((j) => j.name).join(", ")}`);
    process.exit(1);
  }
  await job.run();
}

/** Schedules every job and keeps running until SIGINT/SIGTERM. */
function startScheduler(): void {
  const scheduled = jobs.map(
    (job) =>
      new Cron(
        job.schedule,
        {
          name: job.name,
          timezone,
          // Skip a tick if the previous run of the same job is still going.
          protect: () => console.warn(`[worker] ${job.name} still running, skipping this run`),
          catch: (err) => console.error(`[worker] ${job.name} failed:`, err),
        },
        async () => {
          console.log(`[worker] ${job.name} started`);
          await job.run();
          console.log(`[worker] ${job.name} finished`);
        },
      ),
  );

  for (const cron of scheduled) {
    console.log(`[worker] scheduled ${cron.name} (${cron.getPattern()}), next run ${cron.nextRun()?.toISOString()}`);
  }

  const shutdown = async (signal: string) => {
    console.log(`[worker] ${signal} received, stopping`);
    for (const cron of scheduled) cron.stop();
    // Let in-flight runs finish so no one gets half a batch of emails.
    while (scheduled.some((cron) => cron.isBusy())) {
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
    process.exit(0);
  };
  process.once("SIGINT", () => void shutdown("SIGINT"));
  process.once("SIGTERM", () => void shutdown("SIGTERM"));
}

const name = process.argv[2];
if (name) {
  runOnce(name).then(
    () => process.exit(0),
    (err) => {
      console.error(err);
      process.exit(1);
    },
  );
} else {
  startScheduler();
}
