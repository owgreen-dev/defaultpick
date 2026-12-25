/** Runs one job immediately, once: `npm run job -- <name>`. */
import { jobs } from "./jobs";

const name = process.argv[2];
const job = jobs.find((j) => j.name === name);
if (!job) {
  console.error(`Usage: npm run job -- <name>\nKnown jobs: ${jobs.map((j) => j.name).join(", ")}`);
  process.exit(1);
}

job.run().then(
  () => console.log(`[job] ${name} done`),
  (err) => {
    console.error(`[job] ${name} failed:`, err);
    process.exit(1);
  },
);
