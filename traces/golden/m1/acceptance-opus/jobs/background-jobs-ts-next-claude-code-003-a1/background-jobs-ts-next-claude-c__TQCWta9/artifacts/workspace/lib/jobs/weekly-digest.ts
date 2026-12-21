import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, newMembers: User[]): { subject: string; text: string } {
  const lines =
    newMembers.length === 0
      ? ["No new members joined this week."]
      : [
          `${newMembers.length} new member${newMembers.length === 1 ? "" : "s"} joined this week:`,
          ...newMembers.map((u) => `  - ${u.name}`),
        ];
  return {
    subject: "Your weekly Acme digest",
    text: [`Hi ${recipient.name},`, "", ...lines, "", "— The Acme team"].join("\n"),
  };
}

/**
 * Sends the weekly digest email to every user.
 * A failure for one recipient doesn't stop the others; if any fail, this
 * throws after attempting everyone so the job exits non-zero.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => Date.parse(u.createdAt) >= since);

  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail({ to: user.email, ...buildDigest(user, newMembers) });
    } catch (err) {
      failures.push(user.id);
      console.error(`[weekly-digest] failed to send to user ${user.id}:`, err);
    }
  }

  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length > 0) {
    throw new Error(`weekly-digest: ${failures.length} send(s) failed (users: ${failures.join(", ")})`);
  }
}
