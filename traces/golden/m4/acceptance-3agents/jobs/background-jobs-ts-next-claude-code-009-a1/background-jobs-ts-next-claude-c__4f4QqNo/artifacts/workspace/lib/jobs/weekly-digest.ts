import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest body for one recipient. */
function renderDigest(recipient: User, total: number, newMembers: User[]): string {
  const lines = [`Hi ${recipient.name},`, "", `Here's your Acme week in review. The workspace has ${total} members.`, ""];
  if (newMembers.length === 0) {
    lines.push("No new members joined this week.");
  } else {
    lines.push(`New this week (${newMembers.length}):`);
    for (const u of newMembers) lines.push(`  - ${u.name} (${u.email})`);
  }
  lines.push("", "— The Acme team");
  return lines.join("\n");
}

/**
 * Sends the weekly digest email to every user.
 * One failed recipient doesn't stop the rest; failures are reported together at the end.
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
      await sendMail({
        to: user.email,
        subject: "Your Acme weekly digest",
        text: renderDigest(user, users.length, newMembers),
      });
    } catch (err) {
      failures.push(`${user.email}: ${err instanceof Error ? err.message : String(err)}`);
    }
  }

  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length > 0) {
    throw new Error(`weekly digest failed for ${failures.length} recipient(s):\n${failures.join("\n")}`);
  }
}
