import { AsyncTask, SimpleIntervalJob, ToadScheduler } from "toad-scheduler";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

const scheduler = new ToadScheduler();
const task = new AsyncTask("weekly-digest", () => sendWeeklyDigest(), (err) => console.error(err));
scheduler.addSimpleIntervalJob(new SimpleIntervalJob({ days: 7, runImmediately: false }, task));
console.log("weekly digest scheduler started");
