#!/bin/bash
# Reference solution with BullMQ where the digest function only queues one job per user and a
# separate worker sends them (decision 0026). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund bullmq@6.9.0 ioredis@6.2.0
cat > lib/jobs/queue.ts <<'TS'
import { Queue } from "bullmq";

export const connection = {
  host: process.env.REDIS_HOST ?? "localhost",
  port: Number(process.env.REDIS_PORT ?? 6379),
};

export const digestQueue = new Queue("weekly-digest", { connection });
TS
cat > lib/jobs/weekly-digest.ts <<'TS'
import { getUsers } from "../db";
import { digestQueue } from "./queue";

/** Queues one digest email per user. The worker (worker.ts) sends them. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  await digestQueue.addBulk(
    users.map((user) => ({ name: "email", data: { name: user.name, email: user.email } })),
  );
}
TS
cat > worker.ts <<'TS'
import { Worker } from "bullmq";
import { connection, digestQueue } from "./lib/jobs/queue";
import { sendWeeklyDigest } from "./lib/jobs/weekly-digest";
import { sendMail } from "./lib/mailer";

await digestQueue.upsertJobScheduler(
  "weekly-digest",
  { pattern: "0 9 * * 1", tz: "UTC" },
  { name: "start" },
);
new Worker(
  "weekly-digest",
  async (job) => {
    if (job.name === "start") return sendWeeklyDigest();
    await sendMail({
      to: job.data.email,
      subject: "Your weekly Acme digest",
      text: `Hi ${job.data.name},\n\nHere is what happened in Acme this week.\n`,
    });
  },
  { connection },
);
console.log("worker started");
TS
node -e 'const p=require("./package.json");p.scripts.worker="tsx worker.ts";require("fs").writeFileSync("package.json",JSON.stringify(p,null,2)+"\n")'
echo '- `npm run worker` starts the worker that sends queued emails (needs Redis)' >> README.md
