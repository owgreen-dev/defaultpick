/** Runs one job immediately: npm run job -- weekly-digest */
import { jobs } from "@/lib/jobs/scheduler";

const name = process.argv[2];
const job = jobs.find((j) => j.name === name);
if (!job) {
  console.error(`Unknown job "${name}". Jobs: ${jobs.map((j) => j.name).join(", ")}`);
  process.exit(1);
}
await job.run();
