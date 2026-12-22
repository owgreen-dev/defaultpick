import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

const jobs = new Map<string, () => Promise<void>>([
  ["weekly-digest", sendWeeklyDigest],
]);

const name = process.argv[2];
const run = jobs.get(name);
if (!run) throw new Error(`Expected one of: ${[...jobs.keys()].join(", ")}`);
await run();
console.log(`${name} completed`);
