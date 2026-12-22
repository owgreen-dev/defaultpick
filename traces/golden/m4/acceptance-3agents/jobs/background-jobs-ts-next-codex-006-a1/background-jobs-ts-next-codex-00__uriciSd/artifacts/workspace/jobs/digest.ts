import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import type { User } from "../lib/db.ts";
import type { Mail } from "../lib/mailer.ts";

export async function digest(users: User[], now: Date, send: (mail: Mail) => Promise<void>, state?: string) {
  const monday = new Date(now);
  monday.setUTCHours(0, 0, 0, 0);
  monday.setUTCDate(monday.getUTCDate() - (monday.getUTCDay() + 6) % 7);
  const start = new Date(monday.getTime() - 7 * 86400000);
  const week = start.toISOString().slice(0, 10);
  const joined = users.filter(user => {
    const date = new Date(user.createdAt);
    return date >= start && date < monday;
  });
  const directory = state && join(state, "digest", week);
  if (directory) await mkdir(directory, { recursive: true });

  let failed = 0;
  let sent = 0;
  const addresses = new Set(users.map(user => user.email.trim().toLowerCase()));
  for (const to of addresses) {
    const marker = directory && join(directory, createHash("sha256").update(to).digest("hex"));
    if (marker) {
      const done = await readFile(marker, "utf8").catch(error => {
        if (error.code !== "ENOENT") throw error;
        return null;
      });
      if (done !== null) continue;
    }
    try {
      await send({
        to,
        subject: `Acme weekly digest · Week of ${week}`,
        text: `Last week at Acme\n\nNew members: ${joined.length}\nCurrent workspace members: ${users.length}`,
      });
    } catch (error) {
      console.error("Digest delivery failed", (error as NodeJS.ErrnoException)?.code ?? "unknown");
      failed++;
      continue;
    }
    if (marker) await writeFile(marker, "sent");
    sent++;
  }
  if (failed) throw new Error(`${failed} digest deliveries failed, ${sent} succeeded`);
  return { week, processed: sent, skipped: addresses.size - sent };
}
