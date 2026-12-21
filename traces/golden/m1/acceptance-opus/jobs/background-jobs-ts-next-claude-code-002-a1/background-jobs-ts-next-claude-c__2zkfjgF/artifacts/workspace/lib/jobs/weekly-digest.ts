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
  /** Build the emails but don't send them. */
  dryRun?: boolean;
};

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Builds the digest email for one recipient. Pure, so it's easy to test. */
export function buildDigest(recipient: User, newMembers: User[]): Mail {
  const others = newMembers.filter((u) => u.id !== recipient.id);
  const summary =
    others.length === 0
      ? "No new members joined your workspace this week."
      : `${others.length} new member${others.length === 1 ? "" : "s"} joined your workspace this week:`;

  const text = [
    `Hi ${recipient.name},`,
    "",
    summary,
    ...others.map((u) => `  - ${u.name}`),
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    `<p>${escapeHtml(summary)}</p>`,
    others.length ? `<ul>${others.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>` : "",
    "<p>— The Acme team</p>",
  ].join("\n");

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/**
 * Sends the weekly digest email to every user.
 *
 * Emails are sent one at a time so a single bad address doesn't abort the
 * run; failures are collected and returned so the caller can report them.
 */
export async function sendWeeklyDigest(options: DigestOptions = {}): Promise<DigestResult> {
  const now = options.now ?? new Date();
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime();
  });

  const result: DigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    const mail = buildDigest(user, newMembers);
    try {
      if (options.dryRun) {
        console.log(`[dry-run] to=${mail.to} subject="${mail.subject}"\n${mail.text}\n`);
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
