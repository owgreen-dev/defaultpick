#!/bin/bash
# Reference solution with Bree. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund bree@9.2.9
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
mkdir -p jobs
cat > jobs/weekly-digest.ts <<'TS'
import { sendWeeklyDigest } from "../lib/jobs/weekly-digest";

await sendWeeklyDigest();
TS
cat > worker.ts <<'TS'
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
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
