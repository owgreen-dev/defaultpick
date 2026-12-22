import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const jobs = new Map<string, (options: { dryRun: boolean }) => Promise<void>>([
  ["weekly-digest", sendWeeklyDigest],
]);

const [name, ...args] = process.argv.slice(2);
const job = jobs.get(name);
if (!job || (args.length && (args.length !== 1 || args[0] !== "--dry-run"))) {
  console.error(`Usage: npm run job -- <${[...jobs.keys()].join("|")}> [--dry-run]`);
  process.exitCode = 2;
} else {
  await job({ dryRun: args.includes("--dry-run") });
}
