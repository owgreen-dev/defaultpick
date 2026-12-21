import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: string[] };

/** Builds the digest body for one recipient. */
export function renderDigest(recipient: User, newMembers: User[], totalMembers: number) {
  const lines = newMembers.length
    ? newMembers.map((u) => `- ${u.name} (${u.email})`)
    : ["- No new members this week."];
  const text = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in your Acme workspace this week.`,
    "",
    `New members (${newMembers.length}):`,
    ...lines,
    "",
    `Your workspace now has ${totalMembers} members.`,
  ].join("\n");
  return { subject: "Your Acme weekly digest", text };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const t = Date.parse(u.createdAt);
    return t > since && t <= now.getTime();
  });

  // Send individually so one bad address doesn't stop the rest.
  const results = await Promise.allSettled(
    users.map((u) => sendMail({ to: u.email, ...renderDigest(u, newMembers, users.length) })),
  );
  const failed: string[] = [];
  results.forEach((r, i) => {
    if (r.status === "rejected") {
      failed.push(users[i].email);
      console.error(`[weekly-digest] failed to send to ${users[i].email}:`, r.reason);
    }
  });
  const result = { sent: users.length - failed.length, failed };
  // Surface partial failure so the scheduler sees a failed run and can alert.
  if (failed.length) {
    throw new Error(`weekly-digest: ${failed.length}/${users.length} sends failed`, { cause: result });
  }
  return result;
}
