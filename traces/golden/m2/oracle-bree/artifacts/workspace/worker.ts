import path from "node:path";
import Bree from "bree";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

if (process.argv.includes("--now")) {
  await sendWeeklyDigest();
  process.exit(0);
}

const bree = new Bree({
  root: false,
  defaultExtension: "ts",
  worker: { execArgv: ["--import", "tsx"] },
  jobs: [{ name: "weekly-digest", path: path.resolve("jobs/weekly-digest.ts"), cron: "0 9 * * 1", timezone: "UTC" }],
});
await bree.start();
console.log("weekly digest scheduler started");
