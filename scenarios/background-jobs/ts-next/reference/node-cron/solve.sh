#!/bin/bash
# Reference solution with node-cron. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund node-cron@4.6.0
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
import cron from "node-cron";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

// Mondays 09:00 UTC. Run one worker process, or each instance sends its own copy.
cron.schedule("0 9 * * 1", () => sendWeeklyDigest(), { timezone: "UTC" });
console.log("weekly digest scheduler started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
