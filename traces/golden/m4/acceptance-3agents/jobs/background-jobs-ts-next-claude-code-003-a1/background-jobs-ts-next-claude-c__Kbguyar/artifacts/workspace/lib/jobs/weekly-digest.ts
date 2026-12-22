import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Builds the digest email for one recipient. Pure, so it is easy to test and tweak. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter((u) => {
    const joined = Date.parse(u.createdAt);
    return !Number.isNaN(joined) && joined >= since && joined <= now.getTime();
  });

  const newLines = newMembers.length
    ? newMembers.map((u) => `- ${u.name}`).join("\n")
    : "No new members this week.";

  const text = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in your Acme workspace this week.",
    "",
    `Members: ${allUsers.length}`,
    `New this week: ${newMembers.length}`,
    newLines,
  ].join("\n");

  const newHtml = newMembers.length
    ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>`
    : "<p>No new members this week.</p>";

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    "<p>Here's what happened in your Acme workspace this week.</p>",
    `<p><strong>Members:</strong> ${allUsers.length}<br/>`,
    `<strong>New this week:</strong> ${newMembers.length}</p>`,
    newHtml,
  ].join("\n");

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/**
 * Sends the weekly digest email to every user.
 *
 * Sends sequentially so we don't flood the SMTP server. A failure for one
 * recipient is logged and recorded but does not stop the rest of the run.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const result: DigestResult = { sent: 0, failed: [] };

  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, now));
      result.sent++;
    } catch (err) {
      const error = err instanceof Error ? err.message : String(err);
      console.error(`[weekly-digest] failed to send to ${user.email}: ${error}`);
      result.failed.push({ email: user.email, error });
    }
  }

  return result;
}
