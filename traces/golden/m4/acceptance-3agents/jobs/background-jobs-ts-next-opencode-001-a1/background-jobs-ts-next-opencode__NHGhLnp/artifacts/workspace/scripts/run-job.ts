/**
 * Runs one recurring job and exits. Intended to be called by an external scheduler
 * (system cron, Kubernetes CronJob, CI schedule, etc.).
 *
 *   npm run job -- <name> [--dry-run]
 *   npm run job -- --list
 */
import { jobs } from "@/lib/jobs";

async function main(): Promise<number> {
  const args = process.argv.slice(2);
  const dryRun = args.includes("--dry-run");
  const name = args.find((a) => !a.startsWith("--"));

  if (args.includes("--list") || !name) {
    console.log("Available jobs:");
    for (const [key, job] of Object.entries(jobs)) {
      console.log(`  ${key.padEnd(20)} ${job.schedule.padEnd(14)} ${job.description}`);
    }
    return args.includes("--list") ? 0 : 1;
  }

  const job = jobs[name];
  if (!job) {
    console.error(`Unknown job "${name}". Run with --list to see available jobs.`);
    return 1;
  }

  const started = Date.now();
  const log = (message: string) => console.log(`[${name}] ${message}`);
  log(`starting${dryRun ? " (dry run)" : ""}`);
  try {
    await job.run({ now: new Date(), dryRun, log });
    log(`finished in ${Date.now() - started}ms`);
    return 0;
  } catch (err) {
    console.error(`[${name}] failed after ${Date.now() - started}ms:`, err);
    return 1;
  }
}

main().then((code) => process.exit(code));
