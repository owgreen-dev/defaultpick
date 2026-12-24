import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

const job = new Cron("0 9 * * 1", { timezone: "UTC", protect: true }, () => sendWeeklyDigest());
console.log("weekly digest scheduled; next run", job.nextRun()?.toISOString());
