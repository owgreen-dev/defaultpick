import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

/** Builds the digest email for one recipient. */
export function buildDigest(recipient: User, newMembers: User[], now: Date): Mail {
  const since = new Date(now.getTime() - WEEK_MS).toDateString();
  const lines = newMembers.length
    ? newMembers.map((u) => `- ${u.name} (joined ${new Date(u.createdAt).toDateString()})`)
    : ["- No new members this week."];

  const text = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in your Acme workspace since ${since}:`,
    "",
    `New members (${newMembers.length}):`,
    ...lines,
    "",
    "— The Acme team",
  ].join("\n");

  const esc = (s: string) =>
    s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const html = `<p>Hi ${esc(recipient.name)},</p>
<p>Here's what happened in your Acme workspace since ${esc(since)}:</p>
<p><strong>New members (${newMembers.length})</strong></p>
<ul>${lines.map((l) => `<li>${esc(l.slice(2))}</li>`).join("")}</ul>
<p>— The Acme team</p>`;

  return { to: recipient.email, subject: "Your weekly Acme digest", text, html };
}

/**
 * Sends the weekly digest email to every user.
 * One failed recipient doesn't stop the rest; failures are returned and logged.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const cutoff = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = new Date(u.createdAt).getTime();
    return t >= cutoff && t <= now.getTime();
  });

  const result: DigestResult = { sent: 0, failed: [] };
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, newMembers, now));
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
