import cron from "node-cron";
import { sendWeeklyDigest } from "./weekly-digest";

const jobs = [
  { name: "weekly-digest", schedule: "0 9 * * 1", run: () => sendWeeklyDigest() },
];

for (const { name, schedule, run } of jobs) {
  const task = cron.schedule(schedule, run, { name, timezone: "UTC", noOverlap: true });
  task.on("execution:failed", ({ execution }) => console.error(name, execution?.error));
  console.info(`Scheduled ${name} (${schedule} UTC), next run ${task.getNextRun()?.toISOString()}`);
}
