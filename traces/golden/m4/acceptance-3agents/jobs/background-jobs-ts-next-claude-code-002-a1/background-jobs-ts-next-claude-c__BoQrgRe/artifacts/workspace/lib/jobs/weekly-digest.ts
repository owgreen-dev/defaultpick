import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest body for one recipient. */
function renderDigest(recipient: User, newMembers: User[]): { text: string; html: string } {
  const lines = newMembers.map((u) => `- ${u.name} (${u.email})`);
  const summary =
    newMembers.length === 0
      ? "No new members joined this week."
      : `${newMembers.length} new member(s) joined this week:`;
  const text = [`Hi ${recipient.name},`, "", summary, ...lines, "", "— Acme"].join("\n");

  const esc = (s: string) =>
    s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const html =
    `<p>Hi ${esc(recipient.name)},</p><p>${esc(summary)}</p>` +
    (newMembers.length
      ? `<ul>${newMembers.map((u) => `<li>${esc(u.name)} (${esc(u.email)})</li>`).join("")}</ul>`
      : "") +
    `<p>— Acme</p>`;
  return { text, html };
}

/**
 * Sends the weekly digest email to every user.
 * Covers the 7 days before `now`. A failure for one recipient doesn't stop
 * the rest; if any send fails, throws after attempting everyone.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime();
  });

  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail({ to: user.email, subject: "Your weekly Acme digest", ...renderDigest(user, newMembers) });
    } catch (err) {
      failures.push(user.email);
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }

  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length) {
    throw new Error(`weekly-digest: ${failures.length} send(s) failed: ${failures.join(", ")}`);
  }
}
