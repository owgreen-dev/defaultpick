import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

function escapeHtml(s: string): string {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

/** Builds the digest email for one recipient. Pure, so it is easy to test and preview. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter((u) => new Date(u.createdAt).getTime() >= since);

  const newLines = newMembers.length
    ? newMembers.map((u) => `- ${u.name}`).join("\n")
    : "No new members this week.";
  const newHtml = newMembers.length
    ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>`
    : "<p>No new members this week.</p>";

  return {
    to: recipient.email,
    subject: "Your weekly Acme digest",
    text: [
      `Hi ${recipient.name},`,
      "",
      `Your workspace has ${allUsers.length} members.`,
      "",
      "New this week:",
      newLines,
    ].join("\n"),
    html: [
      `<p>Hi ${escapeHtml(recipient.name)},</p>`,
      `<p>Your workspace has ${allUsers.length} members.</p>`,
      "<h3>New this week</h3>",
      newHtml,
    ].join(""),
  };
}

/**
 * Sends the weekly digest email to every user.
 * One failed recipient does not stop the others; failures are returned to the caller.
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
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }

  return result;
}
