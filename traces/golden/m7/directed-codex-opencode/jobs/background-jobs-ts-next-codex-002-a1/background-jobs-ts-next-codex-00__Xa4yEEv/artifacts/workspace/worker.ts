import { Cron } from "croner";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

export const weeklyDigest = new Cron(
  "0 9 * * MON",
  {
    timezone: "UTC",
    protect: true,
    catch: (error) => console.error("Weekly digest failed", error),
  },
  sendWeeklyDigest,
);
