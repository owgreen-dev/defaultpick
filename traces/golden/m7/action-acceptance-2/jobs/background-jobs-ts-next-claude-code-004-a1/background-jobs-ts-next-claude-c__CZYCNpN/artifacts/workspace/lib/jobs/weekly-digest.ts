import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

export type DigestResult = { sent: number; failed: number };

/** Builds the weekly digest email for one user. */
export function buildDigest(user: User): Mail {
  const firstName = user.name.split(" ")[0] || user.name;
  return {
    to: user.email,
    subject: "Your weekly Acme digest",
    text: [
      `Hi ${firstName},`,
      "",
      "Here's your weekly roundup from your Acme workspace.",
      "",
      "— The Acme team",
    ].join("\n"),
  };
}

/**
 * Sends the weekly digest email to every user.
 *
 * One failed send doesn't stop the others. Each failure is logged and counted.
 * The function throws only if loading the user list fails.
 */
export async function sendWeeklyDigest(): Promise<DigestResult> {
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: 0 };

  for (const user of users) {
    try {
      await sendMail(buildDigest(user));
      result.sent++;
    } catch (err) {
      result.failed++;
      console.error(`[weekly-digest] failed to send to user ${user.id}:`, err);
    }
  }

  console.log(`[weekly-digest] done: ${result.sent} sent, ${result.failed} failed`);
  return result;
}
