import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

/** Users who joined in the 7 days up to `now`. */
export function newMembersSince(users: User[], now: Date): User[] {
  const since = now.getTime() - WEEK_MS;
  return users.filter((u) => {
    const joined = Date.parse(u.createdAt);
    return joined > since && joined <= now.getTime();
  });
}

export function buildDigest(recipient: User, users: User[], newMembers: User[]) {
  const lines = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in your Acme workspace this week.",
    "",
    newMembers.length === 0
      ? "No new members joined this week."
      : `${newMembers.length} new member${newMembers.length === 1 ? "" : "s"} joined:`,
    ...newMembers.map((u) => `  - ${u.name}`),
    "",
    `Your workspace now has ${users.length} member${users.length === 1 ? "" : "s"}.`,
  ];
  return { to: recipient.email, subject: "Your weekly Acme digest", text: lines.join("\n") };
}

/**
 * Sends the weekly digest email to every user.
 * A failed send is recorded and does not stop delivery to the remaining users.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const newMembers = newMembersSince(users, now);
  const result: DigestResult = { sent: 0, failed: [] };

  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, newMembers));
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }

  return result;
}
