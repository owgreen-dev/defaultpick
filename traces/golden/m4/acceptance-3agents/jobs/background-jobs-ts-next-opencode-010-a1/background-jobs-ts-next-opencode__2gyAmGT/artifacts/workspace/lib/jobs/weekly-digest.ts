import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

/**
 * Sends the weekly digest email to every user.
 *
 * Emails are sent one at a time so a large user list doesn't flood the SMTP
 * server. A failure for one recipient doesn't stop the rest; failures are
 * collected and the function throws at the end so the run is reported as failed.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => new Date(u.createdAt) >= since);

  const result: DigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users.length, newMembers));
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }

  if (result.failed.length > 0) {
    const list = result.failed.map((f) => `${f.email}: ${f.error}`).join("; ");
    throw new Error(`Weekly digest: sent ${result.sent}, failed ${result.failed.length} (${list})`);
  }
  return result;
}

export function buildDigest(user: User, memberCount: number, newMembers: User[]): Mail {
  const others = newMembers.filter((m) => m.id !== user.id);
  const newLine =
    others.length === 0
      ? "No new members joined this week."
      : `New this week: ${others.map((m) => m.name).join(", ")}.`;

  const text = [
    `Hi ${user.name},`,
    "",
    "Here's your weekly Acme digest.",
    "",
    `Your workspace has ${memberCount} member${memberCount === 1 ? "" : "s"}.`,
    newLine,
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(user.name)},</p>`,
    "<p>Here's your weekly Acme digest.</p>",
    `<p>Your workspace has ${memberCount} member${memberCount === 1 ? "" : "s"}.<br>${escapeHtml(newLine)}</p>`,
    "<p>— The Acme team</p>",
  ].join("\n");

  return { to: user.email, subject: "Your weekly Acme digest", text, html };
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
