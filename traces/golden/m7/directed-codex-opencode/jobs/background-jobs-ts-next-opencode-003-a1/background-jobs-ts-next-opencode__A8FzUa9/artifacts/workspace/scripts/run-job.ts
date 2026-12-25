/** Runs a single job once, immediately: `npm run job -- <name>`. Useful for testing and manual reruns. */
import { jobs } from "@/lib/jobs";

const name = process.argv[2];
const job = jobs.find((j) => j.name === name);

if (!job) {
  console.error(`Usage: npm run job -- <name>\nAvailable jobs: ${jobs.map((j) => j.name).join(", ")}`);
  process.exit(1);
}

try {
  await job.run();
  process.exit(0);
} catch (err) {
  console.error(`[run-job] ${job.name} failed:`, err);
  process.exit(1);
}
