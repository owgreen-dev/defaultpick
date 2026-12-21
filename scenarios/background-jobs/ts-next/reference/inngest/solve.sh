#!/bin/bash
# Reference solution with Inngest. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund inngest@4.28.1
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
mkdir -p lib/inngest app/api/inngest
cat > lib/inngest/client.ts <<'TS'
import { Inngest } from "inngest";

export const inngest = new Inngest({ id: "acme-saas" });
TS
cat > lib/inngest/functions.ts <<'TS'
import { inngest } from "./client";
import { sendWeeklyDigest } from "../jobs/weekly-digest";

export const weeklyDigest = inngest.createFunction(
  { id: "weekly-digest", triggers: [{ cron: "TZ=UTC 0 9 * * 1" }] },
  async ({ step }) => {
    await step.run("send-weekly-digest", () => sendWeeklyDigest());
  },
);
TS
cat > app/api/inngest/route.ts <<'TS'
import { serve } from "inngest/next";
import { inngest } from "@/lib/inngest/client";
import { weeklyDigest } from "@/lib/inngest/functions";

export const { GET, POST, PUT } = serve({ client: inngest, functions: [weeklyDigest] });
TS
