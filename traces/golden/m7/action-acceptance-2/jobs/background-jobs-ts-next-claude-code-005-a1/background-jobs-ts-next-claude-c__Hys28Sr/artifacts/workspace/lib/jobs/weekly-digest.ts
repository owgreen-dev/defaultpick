import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds one user's digest from the people who joined in the past week. */
function buildDigest(user: User, newMembers: User[]) {
  const others = newMembers.filter((m) => m.id !== user.id);
  const lines = others.length
    ? others.map((m) => `- ${m.name} (${m.email})`)
    : ["No new members joined this week."];
  const text = [`Hi ${user.name},`, "", "Here's what happened in your Acme workspace this week.", "", "New members:", ...lines].join("\n");
  return { to: user.email, subject: "Your weekly Acme digest", text };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime();
  });

  // One failed address shouldn't stop everyone else's digest.
  const results = await Promise.allSettled(users.map((u) => sendMail(buildDigest(u, newMembers))));
  const failed = results.flatMap((r, i) => (r.status === "rejected" ? [{ email: users[i].email, reason: r.reason }] : []));
  for (const f of failed) console.error(`[weekly-digest] failed to send to ${f.email}:`, f.reason);
  console.log(`[weekly-digest] sent ${users.length - failed.length}/${users.length}`);
  if (failed.length) throw new Error(`weekly digest failed for ${failed.length} of ${users.length} users`);
}
