import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest body for one recipient. */
function renderDigest(recipient: User, newMembers: User[], since: Date): { text: string; html: string } {
  const sinceLabel = since.toISOString().slice(0, 10);
  const lines =
    newMembers.length === 0
      ? ["No new members joined this week."]
      : [`${newMembers.length} new member(s) joined since ${sinceLabel}:`, ...newMembers.map((u) => `  - ${u.name}`)];
  const text = [`Hi ${recipient.name},`, "", "Here's what happened in your Acme workspace this week.", "", ...lines, "", "— Acme"].join("\n");

  const esc = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const list =
    newMembers.length === 0
      ? "<p>No new members joined this week.</p>"
      : `<p>${newMembers.length} new member(s) joined since ${sinceLabel}:</p><ul>${newMembers
          .map((u) => `<li>${esc(u.name)}</li>`)
          .join("")}</ul>`;
  const html = `<p>Hi ${esc(recipient.name)},</p><p>Here's what happened in your Acme workspace this week.</p>${list}<p>— Acme</p>`;
  return { text, html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<{ sent: number; failed: number }> {
  const since = new Date(now.getTime() - WEEK_MS);
  const users = await getUsers();
  const newMembers = users.filter((u) => {
    const t = new Date(u.createdAt).getTime();
    return t >= since.getTime() && t < now.getTime();
  });

  let sent = 0;
  let failed = 0;
  // One failed recipient shouldn't stop the rest of the batch.
  for (const user of users) {
    try {
      await sendMail({ to: user.email, subject: "Your weekly Acme digest", ...renderDigest(user, newMembers, since) });
      sent++;
    } catch (err) {
      failed++;
      console.error(`[weekly-digest] failed to send to ${user.id}:`, err);
    }
  }
  if (failed > 0 && sent === 0) throw new Error(`weekly-digest: all ${failed} sends failed`);
  return { sent, failed };
}
