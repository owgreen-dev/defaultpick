/** Usage: npm run job -- <name>   (e.g. from system cron or a Kubernetes CronJob) */
import { isJobName, jobs, runJob } from "../lib/jobs";

const name = process.argv[2];
if (!name || !isJobName(name)) {
  console.error(`Usage: npm run job -- <name>\nAvailable jobs: ${Object.keys(jobs).join(", ")}`);
  process.exit(2);
}
runJob(name).then(
  () => process.exit(0),
  () => process.exit(1),
);
