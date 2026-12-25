import { getUsers, type User } from "@/lib/db";
import { sendMail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function renderDigest(recipient: User, newMembers: User[]): { text: string; html: string } {
  const intro =
    newMembers.length === 0
      ? "No new members joined Acme this week."
      : `${newMembers.length} new ${newMembers.length === 1 ? "member" : "members"} joined Acme this week:`;
  const escape = (s: string) =>
    s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const text = [`Hi ${recipient.name},`, "", intro, ...newMembers.map((u) => `- ${u.name} (${u.email})`)].join("\n");
  const html = [
    `<p>Hi ${escape(recipient.name)},</p>`,
    `<p>${escape(intro)}</p>`,
    newMembers.length > 0
      ? `<ul>${newMembers.map((u) => `<li>${escape(u.name)} (${escape(u.email)})</li>`).join("")}</ul>`
      : "",
  ].join("");
  return { text, html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const created = Date.parse(u.createdAt);
    return created > since && created <= now.getTime();
  });

  // One bad address shouldn't stop everyone else's digest, so send to all and report failures at the end.
  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail({ to: user.email, subject: "Your weekly Acme digest", ...renderDigest(user, newMembers) });
    } catch (err) {
      failures.push(user.email);
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }

  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length} digests`);
  if (failures.length > 0) {
    throw new Error(`weekly digest failed for ${failures.length} recipient(s): ${failures.join(", ")}`);
  }
}
