import { sendWeeklyDigest } from "../lib/jobs/weekly-digest.ts";

const jobs = new Map<string, () => Promise<void>>([
  ["weekly-digest", sendWeeklyDigest],
]);

const [name, ...extra] = process.argv.slice(2);
const run = jobs.get(name);
if (!run || extra.length) {
  console.error(`Usage: npm run job -- <${[...jobs.keys()].join("|")}>`);
  process.exitCode = 1;
} else {
  await run();
}
