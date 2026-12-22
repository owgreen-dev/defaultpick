import { appendFile, mkdir, readFile } from "node:fs/promises";
import { join } from "node:path";
import { getUsers } from "../db.ts";
import { sendMail } from "../mailer.ts";

/** Run under a single scheduler lock. Record SMTP successes for same-week retries. */
export async function sendWeeklyDigest({
  now = new Date(),
  loadUsers = getUsers,
  deliver = sendMail,
  stateDir = process.env.DIGEST_STATE_DIR ?? "data/digest-state",
} = {}): Promise<void> {
  const end = new Date(now);
  end.setUTCHours(0, 0, 0, 0);
  end.setUTCDate(end.getUTCDate() - (end.getUTCDay() + 6) % 7);
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 7);
  const week = start.toISOString().slice(0, 10);
  const users = await loadUsers();
  const joined = users.filter(user => {
    const date = new Date(user.createdAt);
    return date >= start && date < end;
  }).length;

  await mkdir(stateDir, { recursive: true });
  const journal = join(stateDir, week + ".jsonl");
  await appendFile(journal, "");
  const sent = new Set((await readFile(journal, "utf8")).split("\n"));
  const failures: Error[] = [];
  for (const user of users) {
    const key = JSON.stringify(user.id);
    if (sent.has(key)) continue;
    try {
      await deliver({
        to: user.email,
        subject: `Acme weekly digest for the week of ${week}`,
        text: `Hi ${user.name},\n\nNew members last week: ${joined}\nCurrent workspace members: ${users.length}\n`,
      });
    } catch {
      failures.push(new Error(`Delivery failed for user ${user.id}`));
      continue;
    }
    await appendFile(journal, key + "\n");
    sent.add(key);
  }
  if (failures.length) throw new AggregateError(failures, "Weekly digest delivery failures");
}
