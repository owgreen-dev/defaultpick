import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest body for one recipient. */
function renderDigest(recipient: User, members: User[], newMembers: User[]): string {
  const lines = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in your Acme workspace this week.`,
    "",
    `Members: ${members.length}`,
  ];
  if (newMembers.length > 0) {
    lines.push("", `New this week (${newMembers.length}):`);
    for (const u of newMembers) lines.push(`  - ${u.name} (${u.email})`);
  } else {
    lines.push("", "No new members joined this week.");
  }
  lines.push("", "— The Acme team");
  return lines.join("\n");
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => Date.parse(u.createdAt) >= since);

  // Send individually so one bad address doesn't stop the rest.
  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail({
        to: user.email,
        subject: "Your Acme weekly digest",
        text: renderDigest(user, users, newMembers),
      });
    } catch (err) {
      failures.push(user.email);
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }
  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length > 0) {
    throw new Error(`weekly-digest: ${failures.length} send(s) failed`);
  }
}
