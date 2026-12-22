import { jobs } from "@/lib/jobs";

function usage(): string {
  const list = Object.entries(jobs)
    .map(([name, job]) => `  ${name.padEnd(20)} ${job.schedule.padEnd(14)} ${job.description}`)
    .join("\n");
  return `Usage: npm run job -- <name> [--dry-run]\n\nJobs (name, schedule UTC, description):\n${list}`;
}

async function main(): Promise<number> {
  const args = process.argv.slice(2);
  const dryRun = args.includes("--dry-run");
  const name = args.find((a) => !a.startsWith("--"));

  if (!name) {
    console.log(usage());
    return 1;
  }
  const job = jobs[name];
  if (!job) {
    console.error(`Unknown job "${name}"\n\n${usage()}`);
    return 1;
  }

  const started = Date.now();
  console.log(`[job] ${name} started${dryRun ? " (dry run)" : ""}`);
  try {
    await job.run({ dryRun });
    console.log(`[job] ${name} succeeded in ${Date.now() - started}ms`);
    return 0;
  } catch (err) {
    console.error(`[job] ${name} failed in ${Date.now() - started}ms:`, err);
    return 1;
  }
}

process.exit(await main());
