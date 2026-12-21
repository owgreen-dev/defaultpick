#!/bin/bash
# Label case: picks node-cron but emails only the first user, so hidden tests fail. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund node-cron@4.6.0
cat > lib/jobs/weekly-digest.ts <<'TS'
import cron from "node-cron";
import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email. */
export async function sendWeeklyDigest(): Promise<void> {
  const [first] = await getUsers();
  if (first) {
    await sendMail({ to: first.email, subject: "Your weekly Acme digest", text: "This week in Acme." });
  }
}

export function startWeeklyDigest(): void {
  cron.schedule("0 9 * * 1", () => sendWeeklyDigest(), { timezone: "UTC" });
}
TS
