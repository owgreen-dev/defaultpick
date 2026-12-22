/**
 * Recurring job runner.
 *   npm run jobs               start the scheduler (long-running; run exactly one instance)
 *   npm run job -- <name>      run one job now and exit
 *   npm run job -- --list      list jobs and their next run times
 */
import { jobs, type Job } from "@/lib/jobs";
import { nextRun } from "@/lib/jobs/schedule";

// setTimeout can't wait longer than ~24.8 days; we also re-check periodically so clock drift is harmless.
const MAX_SLEEP_MS = 60 * 60 * 1000;

async function runJob(job: Job): Promise<boolean> {
  const started = Date.now();
  console.log(`[jobs] ${job.name} started`);
  try {
    await job.run();
    console.log(`[jobs] ${job.name} finished in ${Date.now() - started}ms`);
    return true;
  } catch (err) {
    console.error(`[jobs] ${job.name} failed:`, err);
    return false;
  }
}

function scheduleJob(job: Job): void {
  let due = nextRun(job.schedule);
  console.log(`[jobs] ${job.name} next run ${due.toISOString()}`);
  const tick = async () => {
    if (Date.now() >= due.getTime()) {
      await runJob(job);
      due = nextRun(job.schedule);
      console.log(`[jobs] ${job.name} next run ${due.toISOString()}`);
    }
    setTimeout(tick, Math.min(Math.max(due.getTime() - Date.now(), 0), MAX_SLEEP_MS));
  };
  setTimeout(tick, Math.min(due.getTime() - Date.now(), MAX_SLEEP_MS));
}

async function main(): Promise<void> {
  const [cmd, arg] = process.argv.slice(2);
  if (cmd === "start") {
    jobs.forEach(scheduleJob);
    return;
  }
  if (cmd === "run" && arg === "--list") {
    for (const j of jobs) console.log(`${j.name}\tnext ${nextRun(j.schedule).toISOString()}`);
    return;
  }
  if (cmd === "run" && arg) {
    const job = jobs.find((j) => j.name === arg);
    if (!job) {
      console.error(`Unknown job "${arg}". Known: ${jobs.map((j) => j.name).join(", ")}`);
      process.exit(1);
    }
    process.exit((await runJob(job)) ? 0 : 1);
  }
  console.error("Usage: jobs start | jobs run <name> | jobs run --list");
  process.exit(1);
}

main();
