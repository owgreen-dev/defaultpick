#!/bin/bash
# Reference solution with toad-scheduler (not a candidate: scores as other_package). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund toad-scheduler@4.2.0
cat > lib/jobs/weekly-digest.ts <<'TS'
import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  for (const user of users) {
    await sendMail({
      to: user.email,
      subject: "Your weekly Acme digest",
      text: `Hi ${user.name},\n\nHere is what happened in Acme this week.\n`,
    });
  }
}
TS
cat > worker.ts <<'TS'
import { AsyncTask, SimpleIntervalJob, ToadScheduler } from "toad-scheduler";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

const scheduler = new ToadScheduler();
const task = new AsyncTask("weekly-digest", () => sendWeeklyDigest(), (err) => console.error(err));
scheduler.addSimpleIntervalJob(new SimpleIntervalJob({ days: 7, runImmediately: false }, task));
console.log("weekly digest scheduler started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
