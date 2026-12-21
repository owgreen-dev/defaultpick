#!/bin/bash
# Reference solution with node-schedule. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund node-schedule@2.1.2
npm install --no-audit --no-fund --save-dev @types/node-schedule@2.1.8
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
import schedule from "node-schedule";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

schedule.scheduleJob({ rule: "0 9 * * 1", tz: "UTC" }, () => sendWeeklyDigest());
console.log("weekly digest scheduler started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
