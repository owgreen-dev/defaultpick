import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: string[] };

function renderDigest(recipient: User, members: User[], newMembers: User[]): string {
  const lines = [
    `Hi ${recipient.name},`,
    "",
    `Here's your weekly Acme digest. Your workspace has ${members.length} members.`,
    "",
  ];
  if (newMembers.length > 0) {
    lines.push(`New this week (${newMembers.length}):`);
    for (const m of newMembers) lines.push(`  - ${m.name} (${m.email})`);
  } else {
    lines.push("No new members joined this week.");
  }
  lines.push("", "— The Acme team");
  return lines.join("\n");
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => new Date(u.createdAt).getTime() >= since);

  const results = await Promise.allSettled(
    users.map((u) =>
      sendMail({
        to: u.email,
        subject: "Your weekly Acme digest",
        text: renderDigest(u, users, newMembers),
      }),
    ),
  );

  const failed: string[] = [];
  results.forEach((r, i) => {
    if (r.status === "rejected") {
      failed.push(users[i].email);
      console.error(`[weekly-digest] failed to send to ${users[i].email}:`, r.reason);
    }
  });

  const result = { sent: users.length - failed.length, failed };
  if (failed.length > 0) {
    throw Object.assign(new Error(`weekly-digest: ${failed.length}/${users.length} sends failed`), { result });
  }
  return result;
}
