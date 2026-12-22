import { getUsers, type User } from "@/lib/db";
import { sendMail, type Mail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { userId: string; error: string }[];
};

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Builds the digest email for one recipient. Pure, so it can be previewed and tested. */
export function buildDigest(recipient: User, allUsers: User[], now: Date): Mail {
  const since = now.getTime() - WEEK_MS;
  const newMembers = allUsers.filter((u) => Date.parse(u.createdAt) >= since);

  const newMembersText = newMembers.length
    ? newMembers.map((u) => `  - ${u.name}`).join("\n")
    : "  No new members this week.";
  const newMembersHtml = newMembers.length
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
      newMembersText,
    ].join("\n"),
    html: [
      `<p>Hi ${escapeHtml(recipient.name)},</p>`,
      `<p>Your workspace has ${allUsers.length} members.</p>`,
      "<h3>New this week</h3>",
      newMembersHtml,
    ].join(""),
  };
}

/**
 * Sends the weekly digest email to every user.
 * A failure for one user is logged and recorded; it does not stop the rest.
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
      console.error(`[weekly-digest] failed for user ${user.id}: ${error}`);
      result.failed.push({ userId: user.id, error });
    }
  }

  console.log(`[weekly-digest] sent ${result.sent}/${users.length}, failed ${result.failed.length}`);
  return result;
}
