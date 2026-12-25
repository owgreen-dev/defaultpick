import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { userId: string; error: string }[];
};

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

/** Builds the digest email for one recipient. Pure, so it can be previewed or tested without SMTP. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter(
    (u) => u.id !== recipient.id && new Date(u.createdAt).getTime() >= since,
  );

  const summary = `Your workspace has ${allUsers.length} members.`;
  const newLines = newMembers.length
    ? newMembers.map((u) => `- ${u.name}`).join("\n")
    : "No new members joined this week.";

  const text = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in Acme this week.",
    "",
    summary,
    "",
    "New members:",
    newLines,
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    "<p>Here's what happened in Acme this week.</p>",
    `<p>${escapeHtml(summary)}</p>`,
    "<h3>New members</h3>",
    newMembers.length
      ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>`
      : "<p>No new members joined this week.</p>",
  ].join("\n");

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/**
 * Sends the weekly digest email to every user.
 * A failure for one user is recorded and does not stop delivery to the others.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: [] };

  // Sequential on purpose: keeps SMTP connection usage and provider rate limits predictable.
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, now));
      result.sent++;
    } catch (err) {
      result.failed.push({ userId: user.id, error: err instanceof Error ? err.message : String(err) });
    }
  }

  return result;
}
