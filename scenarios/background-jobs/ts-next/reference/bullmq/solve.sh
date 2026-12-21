#!/bin/bash
# Reference solution with BullMQ. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund bullmq@6.9.0
cat > lib/jobs/weekly-digest.ts <<'TS'
import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends one digest email to every user. Called by the weekly scheduler. */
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
cat > lib/jobs/queue.ts <<'TS'
import { Queue } from "bullmq";

export const connection = {
  host: process.env.REDIS_HOST ?? "localhost",
  port: Number(process.env.REDIS_PORT ?? 6379),
};

export const digestQueue = new Queue("weekly-digest", { connection });

/** Registers the weekly schedule (Mondays 09:00 UTC). Safe to call repeatedly. */
export async function scheduleWeeklyDigest(): Promise<void> {
  await digestQueue.upsertJobScheduler("weekly-digest", { pattern: "0 9 * * 1", tz: "UTC" });
}
TS
cat > worker.ts <<'TS'
import { Worker } from "bullmq";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";
import { connection, scheduleWeeklyDigest } from "./lib/jobs/queue";

await scheduleWeeklyDigest();
new Worker("weekly-digest", async () => sendWeeklyDigest(), { connection });
console.log("weekly digest worker started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
