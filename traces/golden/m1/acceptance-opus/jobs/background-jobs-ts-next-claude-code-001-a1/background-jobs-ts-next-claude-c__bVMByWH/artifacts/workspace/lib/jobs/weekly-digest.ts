import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = { sent: number; failed: string[] };

function renderDigest(recipient: User, newMembers: User[], total: number) {
  const subject =
    newMembers.length > 0
      ? `Your weekly Acme digest: ${newMembers.length} new member${newMembers.length === 1 ? "" : "s"}`
      : "Your weekly Acme digest";
  const lines = [
    `Hi ${recipient.name},`,
    "",
    newMembers.length > 0
      ? `New members this week:\n${newMembers.map((u) => `- ${u.name}`).join("\n")}`
      : "No new members joined this week.",
    "",
    `Your workspace now has ${total} member${total === 1 ? "" : "s"}.`,
  ];
  return { subject, text: lines.join("\n") };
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
  const failed = users.filter((_, i) => results[i].status === "rejected").map((u) => u.email);
  results.forEach((r, i) => {
    if (r.status === "rejected") console.error(`[weekly-digest] failed for ${users[i].email}:`, r.reason);
  });
  const sent = users.length - failed.length;
  // Surface failures to the job runner (non-zero exit / HTTP 500) so cron monitoring notices.
  if (failed.length > 0) throw new Error(`weekly digest: ${failed.length} of ${users.length} failed (${sent} sent)`);
  return { sent, failed };
}
