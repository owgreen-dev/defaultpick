import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: { email: string; error: string }[] };

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Builds one user's digest from the users who joined in the past week. */
export function buildDigest(user: User, newMembers: User[]) {
  const others = newMembers.filter((m) => m.id !== user.id);
  const subject = "Your weekly Acme digest";
  const intro = `Hi ${user.name},`;
  const summary =
    others.length === 0
      ? "No new teammates joined this week."
      : `${others.length} new teammate${others.length === 1 ? "" : "s"} joined this week:`;

  const text = [intro, "", summary, ...others.map((m) => `- ${m.name} (${m.email})`)].join("\n");
  const html =
    `<p>${escapeHtml(intro)}</p><p>${escapeHtml(summary)}</p>` +
    (others.length
      ? `<ul>${others.map((m) => `<li>${escapeHtml(m.name)} (${escapeHtml(m.email)})</li>`).join("")}</ul>`
      : "");

  return { to: user.email, subject, text, html };
}

/** Sends the weekly digest email to every user. One failed send doesn't stop the rest. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime();
  });

  const result: DigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, newMembers));
      result.sent++;
    } catch (err) {
      result.failed.push({ email: user.email, error: err instanceof Error ? err.message : String(err) });
    }
  }
  return result;
}
