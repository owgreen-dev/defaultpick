import { mkdir, rm, writeFile } from "node:fs/promises";
import path from "node:path";
import { getUsers } from "../db";
import { sendMail } from "../mailer";

const day = 86_400_000;
const date = (ms: number) => new Date(ms).toISOString().slice(0, 10);

/** Send each member a summary of the last complete Monday–Sunday UTC week. */
export async function sendWeeklyDigest({
  now = new Date(),
  users = getUsers,
  send = sendMail,
  stateDir = process.env.JOB_STATE_DIR ?? ".job-state",
  dryRun = false,
} = {}): Promise<void> {
  const monday = new Date(now);
  monday.setUTCHours(0, 0, 0, 0);
  const end = monday.getTime() - ((monday.getUTCDay() + 6) % 7) * day;
  const start = end - 7 * day;
  const members = await users();
  const joined = members.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < end;
  });
  const subject = `Acme weekly digest · ${date(start)} to ${date(end - day)}`;
  const summary = `New members last week: ${joined.length}\nCurrent members: ${members.length}`;
  console.log(subject, summary);
  if (dryRun) return;

  const directory = path.join(stateDir, "weekly-digest", date(start));
  await mkdir(directory, { recursive: true });
  const failures: unknown[] = [];
  let sent = 0;
  for (const member of members) {
    // Exclusive creation also protects against overlapping invocations.
    const claim = path.join(directory, encodeURIComponent(member.id) + ".claim");
    try {
      await writeFile(claim, "", { flag: "wx" });
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === "EEXIST") continue;
      throw error;
    }
    try {
      await send({ to: member.email, subject, text: `Hi ${member.name},\n\n${summary}` });
      sent++;
    } catch (cause) {
      await rm(claim);
      failures.push(new Error(`Digest failed for member ${member.id}`, { cause }));
    }
  }
  console.log(`Sent ${sent}, failed ${failures.length}, skipped ${members.length - sent - failures.length}`);
  if (failures.length) throw new AggregateError(failures, "Weekly digest incomplete");
}
