/**
 * Runs one recurring job by name, for use by an external scheduler (cron, k8s CronJob, CI).
 *   npm run job -- weekly-digest
 * Exits non-zero if the job throws or reports failures, so the scheduler can alert.
 */
import { jobs } from "../lib/jobs";

async function main(): Promise<number> {
  const name = process.argv[2];
  const job = name ? jobs[name] : undefined;

  if (!job) {
    console.error(name ? `Unknown job: ${name}` : "Usage: npm run job -- <name>");
    console.error("Available jobs:");
    for (const [key, j] of Object.entries(jobs)) console.error(`  ${key}  (${j.schedule})  ${j.description}`);
    return 2;
  }

  const started = Date.now();
  console.log(`[job:${name}] started`);
  try {
    const result = await job.run();
    const ms = Date.now() - started;
    console.log(`[job:${name}] finished in ${ms}ms`, result ?? "");
    return result?.failed?.length ? 1 : 0;
  } catch (err) {
    console.error(`[job:${name}] failed`, err);
    return 1;
  }
}

main().then((code) => process.exit(code));
