import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestOptions = {
  /** End of the digest window. Defaults to now. */
  now?: Date;
  /** Build the emails and log them instead of sending. */
  dryRun?: boolean;
};

export type DigestResult = {
  recipients: number;
  sent: number;
  failed: { email: string; error: string }[];
  skipped: boolean;
};

/**
 * Sends the weekly digest email to every user.
 *
 * The digest covers members who joined in the 7 days before `now`.
 * If nobody joined, no email is sent (avoids empty "nothing happened" mail).
 * A failure for one recipient does not stop the others; failures are returned.
 */
export async function sendWeeklyDigest(options: DigestOptions = {}): Promise<DigestResult> {
  const now = options.now ?? new Date();
  const since = new Date(now.getTime() - WEEK_MS);

  const users = await getUsers();
  const newMembers = users.filter((u) => {
    const joined = new Date(u.createdAt);
    return joined > since && joined <= now;
  });

  const result: DigestResult = { recipients: users.length, sent: 0, failed: [], skipped: false };
  if (newMembers.length === 0) {
    result.skipped = true;
    return result;
  }

  for (const user of users) {
    const mail = buildDigest(user, newMembers, users.length);
    if (options.dryRun) {
      console.log(`[dry-run] to=${mail.to} subject="${mail.subject}"\n${mail.text}\n`);
      result.sent++;
      continue;
    }
    try {
      await sendMail(mail);
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }
  return result;
}

function buildDigest(recipient: User, newMembers: User[], totalMembers: number) {
  const count = newMembers.length;
  const subject = `Your Acme weekly digest: ${count} new member${count === 1 ? "" : "s"}`;
  const text = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in your Acme workspace this week.`,
    "",
    `New members (${count}):`,
    ...newMembers.map((m) => `  - ${m.name} (${m.email})`),
    "",
    `Your workspace now has ${totalMembers} members.`,
  ].join("\n");
  return { to: recipient.email, subject, text };
}
