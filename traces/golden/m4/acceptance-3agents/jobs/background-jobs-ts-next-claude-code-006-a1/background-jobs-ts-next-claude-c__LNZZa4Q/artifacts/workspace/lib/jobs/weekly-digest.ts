import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/**
 * Sends the weekly digest email to every user.
 *
 * The digest lists members who joined in the 7 days before `now`. If nobody
 * joined, no email is sent. A failure for one recipient doesn't stop the rest;
 * if any send fails, this throws after attempting everyone so the job exits non-zero.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => {
    const joined = new Date(u.createdAt);
    return joined > since && joined <= now;
  });

  if (newMembers.length === 0) {
    console.log("weekly-digest: no new members this week, nothing sent");
    return;
  }

  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, newMembers));
    } catch (err) {
      failures.push(user.email);
      console.error(`weekly-digest: failed to send to ${user.email}:`, err);
    }
  }

  const sent = users.length - failures.length;
  console.log(`weekly-digest: sent ${sent}/${users.length}`);
  if (failures.length > 0) {
    throw new Error(`weekly-digest: ${failures.length} send(s) failed: ${failures.join(", ")}`);
  }
}

function buildDigest(recipient: User, newMembers: User[]) {
  const lines = newMembers.map((m) => `- ${m.name} (${m.email})`);
  return {
    to: recipient.email,
    subject: `Your Acme weekly digest: ${newMembers.length} new member${newMembers.length === 1 ? "" : "s"}`,
    text: [`Hi ${recipient.name},`, "", "New members who joined Acme this week:", ...lines].join("\n"),
  };
}
