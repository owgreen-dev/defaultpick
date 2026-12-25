import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => new Date(u.createdAt) >= since);

  // Send to each user independently so one bad address doesn't stop the rest.
  const results = await Promise.allSettled(
    users.map((user) => sendMail(buildDigest(user, newMembers))),
  );

  const failures = results.flatMap((r, i) =>
    r.status === "rejected" ? [{ email: users[i].email, reason: r.reason }] : [],
  );
  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length > 0) {
    for (const f of failures) console.error(`[weekly-digest] failed for ${f.email}:`, f.reason);
    throw new Error(`weekly digest failed for ${failures.length} of ${users.length} users`);
  }
}

function buildDigest(user: User, newMembers: User[]) {
  const lines =
    newMembers.length > 0
      ? newMembers.map((m) => `- ${m.name}`).join("\n")
      : "No new members joined this week.";
  return {
    to: user.email,
    subject: "Your weekly Acme digest",
    text: `Hi ${user.name},\n\nHere's what happened in your workspace this week.\n\nNew members:\n${lines}\n\n— Acme`,
  };
}
