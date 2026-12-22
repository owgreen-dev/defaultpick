/**
 * Runs one recurring job by name and exits. Meant to be invoked by an
 * external scheduler (cron, platform scheduled task, etc.).
 *
 *   npm run job -- weekly-digest
 *
 * Exits non-zero on failure so the scheduler can alert.
 */
import { jobs } from "@/lib/jobs";

async function main(): Promise<number> {
  const name = process.argv[2];
  const job = name ? jobs[name] : undefined;
  if (!job) {
    console.error(`Usage: npm run job -- <name>\nAvailable jobs: ${Object.keys(jobs).join(", ")}`);
    return 2;
  }
  const started = Date.now();
  console.log(`[job] ${name} started`);
  try {
    await job();
    console.log(`[job] ${name} succeeded in ${Date.now() - started}ms`);
    return 0;
  } catch (err) {
    console.error(`[job] ${name} failed in ${Date.now() - started}ms:`, err);
    return 1;
  }
}

main().then((code) => process.exit(code));
