import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

/** Builds the digest for one recipient. */
export function buildDigest(recipient: User, users: User[], now = new Date()) {
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => new Date(u.createdAt) >= since && u.id !== recipient.id);

  const lines = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in your Acme workspace this week:`,
    "",
    `- Total members: ${users.length}`,
    `- New members this week: ${newMembers.length}`,
    ...newMembers.map((u) => `  • ${u.name} (${u.email})`),
    "",
    "— The Acme team",
  ];

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    `<p>Here's what happened in your Acme workspace this week:</p>`,
    `<ul><li>Total members: ${users.length}</li><li>New members this week: ${newMembers.length}</li></ul>`,
    newMembers.length
      ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)} (${escapeHtml(u.email)})</li>`).join("")}</ul>`
      : "",
    `<p>— The Acme team</p>`,
  ].join("");

  return { to: recipient.email, subject: "Your weekly Acme digest", text: lines.join("\n"), html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  const now = new Date();

  // Send individually so one bad address doesn't stop the rest.
  const results = await Promise.allSettled(users.map((u) => sendMail(buildDigest(u, users, now))));
  const failed = results.flatMap((r, i) => (r.status === "rejected" ? [{ email: users[i].email, reason: r.reason }] : []));

  console.log(`[weekly-digest] sent ${users.length - failed.length}/${users.length}`);
  if (failed.length) {
    for (const f of failed) console.error(`[weekly-digest] failed for ${f.email}:`, f.reason);
    throw new Error(`weekly digest failed for ${failed.length} recipient(s)`);
  }
}
