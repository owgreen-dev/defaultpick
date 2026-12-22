import { createHash } from "node:crypto";
import { mkdir, open, unlink } from "node:fs/promises";
import { join } from "node:path";
import type { User } from "../lib/db.ts";
import type { Mail } from "../lib/mailer.ts";

const day = 86400000;

export async function weeklyDigest(users: User[], now: Date, state: string,
                                   send: (mail: Mail) => Promise<void>) {
  const monday = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(),
    now.getUTCDate() - (now.getUTCDay() + 6) % 7);
  const start = monday - 7 * day;
  const week = new Date(start).toISOString().slice(0, 10);
  const joined = users.filter(user => {
    const time = Date.parse(user.createdAt);
    return time >= start && time < monday;
  }).length;

  const dir = join(state, "weekly-digest", week);
  await mkdir(dir, { recursive: true });
  let sent = 0;
  let skipped = 0;
  let failed = 0;
  for (const user of users) {
    // Claim before SMTP so overlapping runs cannot both send.
    const key = createHash("sha256").update(user.id).digest("hex");
    const receipt = join(dir, key);
    try {
      await (await open(receipt, "wx")).close();
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== "EEXIST") throw error;
      skipped++;
      continue;
    }
    try {
      await send({
        to: user.email,
        subject: `Acme weekly digest · Week of ${week}`,
        text: `Hi ${user.name},\n\nNew members for the week starting ${week} (UTC): ${joined}\nCurrent workspace members: ${users.length}\n`,
      });
      sent++;
    } catch (error) {
      failed++;
      console.error("Digest delivery failed", key, (error as NodeJS.ErrnoException)?.code);
      await unlink(receipt);
    }
  }
  console.log("Weekly digest", { week, sent, skipped, failed });
  if (failed) throw new Error(`${failed} digest deliveries failed`);
}
