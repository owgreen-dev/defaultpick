import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function buildDigest(user: User, users: User[], newMembers: User[]) {
  const subject = "Your weekly Acme digest";
  const joined = newMembers.length
    ? newMembers.map((u) => `- ${u.name} (${u.email})`).join("\n")
    : "No new members this week.";
  const text = [
    `Hi ${user.name},`,
    "",
    `Your workspace has ${users.length} members.`,
    "",
    "New this week:",
    joined,
    "",
    "— Acme",
  ].join("\n");
  const html = [
    `<p>Hi ${escapeHtml(user.name)},</p>`,
    `<p>Your workspace has ${users.length} members.</p>`,
    "<p><strong>New this week:</strong></p>",
    newMembers.length
      ? `<ul>${newMembers.map((u) => `<li>${escapeHtml(u.name)} (${escapeHtml(u.email)})</li>`).join("")}</ul>`
      : "<p>No new members this week.</p>",
    "<p>— Acme</p>",
  ].join("");
  return { to: user.email, subject, text, html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => new Date(u.createdAt).getTime() >= since);

  let failed = 0;
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, newMembers));
    } catch (err) {
      failed++;
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }
  console.log(`[weekly-digest] sent ${users.length - failed}/${users.length}`);
  if (failed) throw new Error(`weekly digest failed for ${failed} of ${users.length} users`);
}
