/**
 * Recurring jobs runner.
 *
 *   npm run jobs              # long-running worker: runs jobs on their schedules
 *   npm run jobs -- run NAME  # run one job now and exit (for manual runs or external cron)
 *   npm run jobs -- list      # show registered jobs
 */
import { findJob, jobs, type Job } from "../lib/jobs";
import { parseCron } from "../lib/jobs/cron";

async function runJob(job: Job): Promise<boolean> {
  const started = Date.now();
  console.log(`[jobs] ${job.name}: starting`);
  try {
    await job.run();
    console.log(`[jobs] ${job.name}: done in ${Date.now() - started}ms`);
    return true;
  } catch (err) {
    console.error(`[jobs] ${job.name}: failed`, err);
    return false;
  }
}

function worker(): void {
  // Parse up front so a bad schedule fails at startup, not at fire time.
  const scheduled = jobs.map((job) => ({ job, matches: parseCron(job.schedule) }));
  const running = new Set<string>();
  let lastTick = -1;

  const tick = () => {
    const now = new Date();
    const minute = Math.floor(now.getTime() / 60_000);
    if (minute !== lastTick) {
      lastTick = minute;
      for (const { job, matches } of scheduled) {
        if (!matches(now)) continue;
        if (running.has(job.name)) {
          console.warn(`[jobs] ${job.name}: previous run still in progress, skipping`);
          continue;
        }
        running.add(job.name);
        void runJob(job).finally(() => running.delete(job.name));
      }
    }
    // Wake just after the next minute boundary.
    setTimeout(tick, 60_000 - (now.getTime() % 60_000) + 50);
  };

  for (const { job } of scheduled) console.log(`[jobs] scheduled ${job.name} (${job.schedule} UTC)`);
  tick();
}

async function main(): Promise<void> {
  const [cmd, name] = process.argv.slice(2);
  if (!cmd) return worker();
  if (cmd === "list") {
    for (const j of jobs) console.log(`${j.name}\t${j.schedule} (UTC)`);
    return;
  }
  if (cmd === "run" && name) {
    const job = findJob(name);
    if (!job) {
      console.error(`Unknown job "${name}". Known: ${jobs.map((j) => j.name).join(", ")}`);
      process.exit(1);
    }
    process.exit((await runJob(job)) ? 0 : 1);
  }
  console.error("Usage: jobs [list | run <name>]");
  process.exit(1);
}

void main();
