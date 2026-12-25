import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function buildDigest(user: User, allUsers: User[], since: Date) {
  const newMembers = allUsers.filter((u) => u.id !== user.id && new Date(u.createdAt) >= since);
  const memberLines = newMembers.length
    ? newMembers.map((u) => `- ${u.name}`).join("\n")
    : "No new members this week.";

  const text = [
    `Hi ${user.name},`,
    "",
    "Here's your weekly Acme digest.",
    "",
    `Your workspace has ${allUsers.length} member${allUsers.length === 1 ? "" : "s"}.`,
    "",
    "New this week:",
    memberLines,
    "",
    "— The Acme team",
  ].join("\n");

  return { to: user.email, subject: "Your weekly Acme digest", text };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<{ sent: number; failed: number }> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);

  let sent = 0;
  let failed = 0;
  // One failed address must not stop everyone else's digest.
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users, since));
      sent++;
    } catch (err) {
      failed++;
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }

  console.log(`[weekly-digest] sent ${sent}, failed ${failed}`);
  return { sent, failed };
}
