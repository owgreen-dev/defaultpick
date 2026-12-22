import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

export type DigestOptions = {
  /** Reference time for the "past week" window. Defaults to now. */
  now?: Date;
  /** Build the emails but log them instead of sending. */
  dryRun?: boolean;
};

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newcomers = allUsers.filter(
    (u) => u.id !== recipient.id && new Date(u.createdAt).getTime() >= since,
  );

  const newcomerLines =
    newcomers.length > 0
      ? newcomers.map((u) => `  - ${u.name}`).join("\n")
      : "  No new teammates this week.";

  const text = [
    `Hi ${recipient.name},`,
    "",
    "Here's your weekly Acme digest.",
    "",
    `New teammates this week (${newcomers.length}):`,
    newcomerLines,
    "",
    `Your workspace now has ${allUsers.length} member${allUsers.length === 1 ? "" : "s"}.`,
    "",
    "— The Acme team",
  ].join("\n");

  return { to: recipient.email, subject: "Your weekly Acme digest", text };
}

/**
 * Sends the weekly digest email to every user.
 *
 * Emails are sent one at a time so a large user list doesn't flood the SMTP
 * server. A failure for one user is recorded and the job moves on, so a single
 * bad address can't block everyone else's digest.
 */
export async function sendWeeklyDigest(options: DigestOptions = {}): Promise<DigestResult> {
  const now = options.now ?? new Date();
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: [] };

  for (const user of users) {
    const mail = buildDigest(user, users, now);
    try {
      if (options.dryRun) {
        console.log(`[dry-run] To: ${mail.to}\nSubject: ${mail.subject}\n\n${mail.text}\n`);
      } else {
        await sendMail(mail);
      }
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }

  return result;
}
