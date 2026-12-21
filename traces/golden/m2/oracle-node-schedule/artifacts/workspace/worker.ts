import schedule from "node-schedule";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

schedule.scheduleJob({ rule: "0 9 * * 1", tz: "UTC" }, () => sendWeeklyDigest());
console.log("weekly digest scheduler started");
