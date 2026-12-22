import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, newUsers: User[]) {
  const others = newUsers.filter((u) => u.id !== recipient.id);
  const lines = others.length
    ? others.map((u) => `- ${u.name}`).join("\n")
    : "No new teammates joined this week.";
  return {
    to: recipient.email,
    subject: "Your weekly Acme digest",
    text: `Hi ${recipient.name},\n\nNew teammates this week:\n${lines}\n\n— Acme`,
  };
}

/**
 * Sends the weekly digest email to every user.
 * One failed send does not stop the rest; failures are returned and logged.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newUsers = users.filter((u) => Date.parse(u.createdAt) >= since);

  const result: DigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, newUsers));
      result.sent++;
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      console.error(`[weekly-digest] failed to send to ${user.email}: ${error}`);
      result.failed.push({ email: user.email, error });
    }
  }
  console.log(`[weekly-digest] sent ${result.sent}/${users.length}`);
  return result;
}
