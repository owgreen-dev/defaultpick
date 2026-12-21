import { Worker } from "bullmq";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";
import { connection, scheduleWeeklyDigest } from "./lib/jobs/queue";

await scheduleWeeklyDigest();
new Worker("weekly-digest", async () => sendWeeklyDigest(), { connection });
console.log("weekly digest worker started");
