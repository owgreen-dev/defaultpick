import { getJob, jobs } from "../lib/jobs";

const name = process.argv[2];
const job = name ? getJob(name) : undefined;

if (!job) {
  console.error(`Usage: npm run job -- <name>\nJobs: ${Object.keys(jobs).join(", ")}`);
  process.exit(1);
}

try {
  await job.run();
} catch (err) {
  console.error(err);
  process.exit(1);
}
// nodemailer keeps the SMTP pool open; exit explicitly once the job is done.
process.exit(0);
