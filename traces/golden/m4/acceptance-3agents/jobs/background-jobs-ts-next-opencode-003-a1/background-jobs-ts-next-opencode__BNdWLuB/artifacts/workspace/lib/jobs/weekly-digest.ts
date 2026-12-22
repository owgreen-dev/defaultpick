import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, users: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime() && u.id !== recipient.id;
  });

  const summary =
    newMembers.length === 0
      ? "No new members joined this week."
      : `${newMembers.length} new member${newMembers.length === 1 ? "" : "s"} joined this week:`;

  const text = [
    `Hi ${recipient.name},`,
    "",
    `Here's your weekly Acme digest. Your workspace has ${users.length} members.`,
    "",
    summary,
    ...newMembers.map((u) => `- ${u.name} (${u.email})`),
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    `<p>Here's your weekly Acme digest. Your workspace has ${users.length} members.</p>`,
    `<p>${summary}</p>`,
    newMembers.length
      ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)} (${escapeHtml(u.email)})</li>`).join("")}</ul>`
      : "",
  ].join("");

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/** Sends the weekly digest email to every user. */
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

  return result;
}
