import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function buildDigest(user: User, users: User[], newMembers: User[]) {
  const newList = newMembers.map((u) => `- ${u.name}`).join("\n");
  const text = [
    `Hi ${user.name},`,
    "",
    "Here's your weekly Acme summary.",
    "",
    `Your workspace has ${users.length} members.`,
    newMembers.length > 0
      ? `New this week (${newMembers.length}):\n${newList}`
      : "No new members joined this week.",
    "",
    "— The Acme team",
  ].join("\n");

  return { to: user.email, subject: "Your weekly Acme summary", text };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => new Date(u.createdAt).getTime() >= since);

  // One failed recipient shouldn't stop everyone else from getting their email.
  const results = await Promise.allSettled(
    users.map((user) => sendMail(buildDigest(user, users, newMembers))),
  );

  const failures = results.flatMap((r, i) =>
    r.status === "rejected" ? [{ email: users[i].email, reason: r.reason }] : [],
  );
  for (const f of failures) {
    console.error(`[weekly-digest] failed to send to ${f.email}:`, f.reason);
  }
  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);

  if (failures.length > 0) {
    throw new Error(`weekly digest failed for ${failures.length} of ${users.length} users`);
  }
}
