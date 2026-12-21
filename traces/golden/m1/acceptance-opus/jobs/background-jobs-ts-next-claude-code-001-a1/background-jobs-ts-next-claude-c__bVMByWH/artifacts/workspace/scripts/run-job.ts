import { jobs, runJob } from "../lib/jobs/index";

const name = process.argv[2];
if (!name) {
  console.log("Usage: npm run job -- <name>\n\nJobs:");
  for (const [n, j] of Object.entries(jobs)) console.log(`  ${n.padEnd(16)} ${j.schedule.padEnd(12)} ${j.description}`);
  process.exit(1);
}

runJob(name).then(
  () => process.exit(0),
  () => process.exit(1),
);
