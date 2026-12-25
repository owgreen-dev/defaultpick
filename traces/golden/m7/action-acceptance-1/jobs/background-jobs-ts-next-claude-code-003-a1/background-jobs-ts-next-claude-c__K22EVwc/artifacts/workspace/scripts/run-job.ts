import { runJob } from "../lib/jobs";

const name = process.argv[2];
if (!name) {
  console.error("usage: npm run job -- <job-name>");
  process.exit(1);
}

try {
  await runJob(name);
  process.exit(0);
} catch (err) {
  console.error(err);
  process.exit(1);
}
