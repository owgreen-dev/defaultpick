/**
 * Runs one recurring job and exits. Scheduling is done externally (cron or the
 * hosting platform's scheduler) so a job runs exactly once per tick, no matter
 * how many app instances are running.
 *
 * Usage: npm run job -- <job-name>
 */
import { jobs } from "@/lib/jobs";

async function main(): Promise<number> {
  const name = process.argv[2];
  const job = name ? jobs[name] : undefined;
  if (!job) {
    console.error(`Usage: npm run job -- <job-name>\nAvailable jobs: ${Object.keys(jobs).join(", ")}`);
    return 2;
  }

  const started = Date.now();
  console.log(`[job:${name}] started at ${new Date(started).toISOString()}`);
  try {
    await job();
    console.log(`[job:${name}] finished in ${Date.now() - started}ms`);
    return 0;
  } catch (err) {
    console.error(`[job:${name}] failed after ${Date.now() - started}ms:`, err);
    return 1;
  }
}

main().then((code) => process.exit(code));
