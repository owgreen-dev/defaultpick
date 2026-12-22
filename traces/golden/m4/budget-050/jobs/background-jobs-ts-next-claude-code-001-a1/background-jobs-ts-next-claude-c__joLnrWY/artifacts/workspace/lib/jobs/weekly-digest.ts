import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

/** Builds one user's digest: who joined the workspace in the past week. */
export function buildDigest(user: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter(
    (u) => u.id !== user.id && new Date(u.createdAt).getTime() >= since,
  );
  const lines = newMembers.length
    ? newMembers.map((u) => `- ${u.name}`).join("\n")
    : "No new members this week.";

  return {
    to: user.email,
    subject: "Your weekly Acme digest",
    text: [
      `Hi ${user.name},`,
      "",
      `Here's what happened in your workspace this week.`,
      "",
      `New members (${newMembers.length}):`,
      lines,
      "",
      `Total members: ${allUsers.length}`,
    ].join("\n"),
  };
}

/** Sends the weekly digest email to every user. One failed send doesn't stop the rest. */
export async function sendWeeklyDigest(now = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: [] };

  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, now));
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }

  console.log(`[weekly-digest] sent=${result.sent} failed=${result.failed.length}`);
  for (const f of result.failed) console.error(`[weekly-digest] failed for ${f.email}: ${f.error}`);
  return result;
}
