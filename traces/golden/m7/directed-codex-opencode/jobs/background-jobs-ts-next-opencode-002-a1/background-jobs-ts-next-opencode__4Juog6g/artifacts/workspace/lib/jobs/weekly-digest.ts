import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function buildDigest(recipient: User, users: User[], newMembers: User[]) {
  const newList = newMembers.map((u) => `${u.name} (${u.email})`);
  const text = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in your Acme workspace this week.",
    "",
    `Members: ${users.length}`,
    newMembers.length > 0
      ? `New this week (${newMembers.length}):\n${newList.map((l) => `- ${l}`).join("\n")}`
      : "No new members joined this week.",
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    "<p>Here's what happened in your Acme workspace this week.</p>",
    `<p><strong>Members:</strong> ${users.length}</p>`,
    newMembers.length > 0
      ? `<p><strong>New this week (${newMembers.length}):</strong></p><ul>${newList
          .map((l) => `<li>${escapeHtml(l)}</li>`)
          .join("")}</ul>`
      : "<p>No new members joined this week.</p>",
    "<p>— The Acme team</p>",
  ].join("\n");

  return { subject: "Your weekly Acme digest", text, html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  const since = Date.now() - WEEK_MS;
  const newMembers = users.filter((u) => Date.parse(u.createdAt) >= since);

  // One failed recipient shouldn't stop the rest from getting their digest.
  const results = await Promise.allSettled(
    users.map((user) => sendMail({ to: user.email, ...buildDigest(user, users, newMembers) })),
  );

  const failed = results.flatMap((r, i) => (r.status === "rejected" ? [{ user: users[i], reason: r.reason }] : []));
  console.log(`[weekly-digest] sent ${users.length - failed.length}/${users.length}`);

  if (failed.length > 0) {
    for (const { user, reason } of failed) {
      console.error(`[weekly-digest] failed for ${user.email}:`, reason);
    }
    throw new Error(`weekly digest failed for ${failed.length} of ${users.length} users`);
  }
}
