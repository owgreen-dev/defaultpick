import { getUsers, type User } from "@/lib/db";
import { sendMail, type Mail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type WeeklyDigestOptions = {
  /** Reference time for the "past week" window. Defaults to now. */
  now?: Date;
  /** Build the emails and log them instead of sending. */
  dryRun?: boolean;
};

export type WeeklyDigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, allUsers: User[], since: Date): Mail {
  const newMembers = allUsers.filter((u) => new Date(u.createdAt) >= since && u.id !== recipient.id);

  const lines = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in your Acme workspace this week.",
    "",
    `Team size: ${allUsers.length} members`,
  ];
  if (newMembers.length > 0) {
    lines.push("", "New members:", ...newMembers.map((u) => `  - ${u.name} (${u.email})`));
  } else {
    lines.push("", "No new members joined this week.");
  }
  lines.push("", "— The Acme team");

  return { to: recipient.email, subject: "Your weekly Acme digest", text: lines.join("\n") };
}

/**
 * Sends the weekly digest email to every user.
 * A failure for one recipient does not stop the others; failures are returned
 * so the caller can report them and exit non-zero.
 */
export async function sendWeeklyDigest(options: WeeklyDigestOptions = {}): Promise<WeeklyDigestResult> {
  const now = options.now ?? new Date();
  const since = new Date(now.getTime() - WEEK_MS);
  const users = await getUsers();

  const result: WeeklyDigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    const mail = buildDigest(user, users, since);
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
