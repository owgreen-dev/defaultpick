import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter(
    (u) => u.id !== recipient.id && Date.parse(u.createdAt) >= since,
  );

  const summary =
    newMembers.length === 0
      ? "No new members joined this week."
      : `${newMembers.length} new member${newMembers.length === 1 ? "" : "s"} joined this week:`;

  const text = [
    `Hi ${recipient.name},`,
    "",
    `Here's your weekly Acme digest. Your workspace has ${allUsers.length} members.`,
    summary,
    ...newMembers.map((u) => `  - ${u.name}`),
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    `<p>Here's your weekly Acme digest. Your workspace has ${allUsers.length} members.</p>`,
    `<p>${summary}</p>`,
    newMembers.length ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>` : "",
    `<p>— The Acme team</p>`,
  ].join("\n");

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/**
 * Sends the weekly digest email to every user.
 * One failed recipient does not stop the rest; failures are returned and logged.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: [] };

  // Sequential on purpose: keeps SMTP load predictable and avoids provider rate limits.
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, now));
      result.sent++;
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      result.failed.push({ email: user.email, error });
      console.error(`[weekly-digest] failed to send to ${user.email}: ${error}`);
    }
  }

  console.log(`[weekly-digest] sent ${result.sent}/${users.length}, failed ${result.failed.length}`);
  return result;
}
