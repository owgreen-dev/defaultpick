import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest.ts";

const digest = new Cron("0 9 * * 1", {
  timezone: "UTC",
  protect: true,
  catch: (error) => console.error("Weekly digest failed", error),
}, sendWeeklyDigest);

console.info("Next weekly digest", digest.nextRun());
