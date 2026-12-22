import { mkdir, open } from "node:fs/promises";
import { join } from "node:path";
import { getUsers } from "../db.ts";
import { sendMail } from "../mailer.ts";

const day = 86_400_000;
const date = (time: number) => new Date(time).toISOString().slice(0, 10);

/** Summarize the last complete Monday–Sunday week in UTC. Run one worker at a time. */
export async function sendWeeklyDigest(now = new Date(), deliver = sendMail): Promise<void> {
  const end = Date.parse(date(now.getTime())) - ((now.getUTCDay() + 6) % 7) * day;
  const start = end - 7 * day;
  const users = await getUsers();
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < end;
  }).length;
  const subject = `Acme weekly digest | ${date(start)} through ${date(end - day)}`;
  const summary = `New members last week: ${joined}\nCurrent workspace members: ${users.length}`;

  const dir = process.env.DIGEST_DIR ?? ".digest";
  await mkdir(dir, { recursive: true });
  const journal = await open(join(dir, date(start) + ".jsonl"), "a+", 0o600);
  try {
    const lines = (await journal.readFile("utf8")).split("\n");
    const sent = new Set(lines.filter(Boolean).map(line => JSON.parse(line) as string));
    let failed = 0;
    for (const user of users) {
      if (sent.has(user.id)) continue;
      try {
        await deliver({ to: user.email, subject, text: `Hi ${user.name},\n\n${summary}\n` });
      } catch (error) {
        failed++;
        console.error("Digest delivery failed", user.id, (error as NodeJS.ErrnoException)?.code);
        continue;
      }
      await journal.appendFile(JSON.stringify(user.id) + "\n");
      await journal.sync();
      sent.add(user.id);
    }
    console.log(`Digest for ${date(start)}: ${sent.size} recorded, ${failed} failed`);
    if (failed) throw new Error(`Failed to send ${failed} weekly digests`);
  } finally {
    await journal.close();
  }
}
