import cron from "node-cron";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

// Mondays 09:00 UTC. Run one worker process, or each instance sends its own copy.
cron.schedule("0 9 * * 1", () => sendWeeklyDigest(), { timezone: "UTC" });
console.log("weekly digest scheduler started");
