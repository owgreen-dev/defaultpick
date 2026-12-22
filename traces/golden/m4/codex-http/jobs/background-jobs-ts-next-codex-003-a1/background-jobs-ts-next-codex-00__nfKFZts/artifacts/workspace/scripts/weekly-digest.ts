import { sendWeeklyDigest } from "../lib/jobs/weekly-digest.ts";

await sendWeeklyDigest();
console.log("Weekly digest complete");
