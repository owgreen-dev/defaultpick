#!/bin/bash
# Reference solution with no scheduling library (hand-rolled timer). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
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
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";

/** Milliseconds until the next Monday 09:00 UTC. */
function msUntilNextRun(now = new Date()): number {
  const next = new Date(now);
  next.setUTCHours(9, 0, 0, 0);
  next.setUTCDate(next.getUTCDate() + ((8 - next.getUTCDay()) % 7));
  if (next <= now) next.setUTCDate(next.getUTCDate() + 7);
  return next.getTime() - now.getTime();
}

function scheduleNext(): void {
  setTimeout(async () => {
    await sendWeeklyDigest().catch((err) => console.error("weekly digest failed", err));
    scheduleNext();
  }, msUntilNextRun());
}

scheduleNext();
console.log("weekly digest scheduler started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
