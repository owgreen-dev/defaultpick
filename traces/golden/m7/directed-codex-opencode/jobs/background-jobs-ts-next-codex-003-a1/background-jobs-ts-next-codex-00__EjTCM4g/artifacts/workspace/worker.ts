import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

function schedule(name: string, pattern: string, run: () => Promise<void>) {
  const job = new Cron(pattern, {
    timezone: "UTC",
    protect: true,
    catch: (error) => console.error(`[${name}] failed`, error),
  }, async () => {
    console.info(`[${name}] started`);
    await run();
    console.info(`[${name}] completed`);
  });
  console.info(`[${name}] next run`, job.nextRun()?.toISOString());
  return job;
}

const jobs = [
  schedule("weekly-digest", "0 9 * * 1", sendWeeklyDigest),
];

// Cancel future timers and let in-flight I/O finish before Node exits.
function shutdown() {
  for (const job of jobs) job.stop();
}

process.once("SIGINT", shutdown);
process.once("SIGTERM", shutdown);
