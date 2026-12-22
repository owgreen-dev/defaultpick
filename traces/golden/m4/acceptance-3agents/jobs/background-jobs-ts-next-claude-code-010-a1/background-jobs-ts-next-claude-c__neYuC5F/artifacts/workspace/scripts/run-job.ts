/**
 * Runs one recurring job by name, then exits.
 *
 *   npm run job -- <name> [--dry-run]
 *   npm run job -- --list
 *
 * Exit code: 0 on success, 1 on failure or unknown job — so the external
 * scheduler can alert on failures.
 */
import { jobs } from "../lib/jobs";

async function main(argv: string[]): Promise<number> {
  const dryRun = argv.includes("--dry-run");
  const name = argv.find((a) => !a.startsWith("--"));

  if (argv.includes("--list") || !name) {
    for (const [n, j] of Object.entries(jobs)) console.log(`${n.padEnd(20)} ${j.schedule.padEnd(14)} ${j.description}`);
    return name || argv.includes("--list") ? 0 : 1;
  }

  const job = jobs[name];
  if (!job) {
    console.error(`Unknown job "${name}". Known jobs: ${Object.keys(jobs).join(", ")}`);
    return 1;
  }

  const started = Date.now();
  console.log(`[${new Date().toISOString()}] ${name}: starting${dryRun ? " (dry run)" : ""}`);
  try {
    const ok = await job.run({ dryRun });
    console.log(`[${new Date().toISOString()}] ${name}: ${ok ? "done" : "finished with errors"} in ${Date.now() - started}ms`);
    return ok ? 0 : 1;
  } catch (err) {
    console.error(`[${new Date().toISOString()}] ${name}: failed`, err);
    return 1;
  }
}

main(process.argv.slice(2)).then((code) => process.exit(code));
