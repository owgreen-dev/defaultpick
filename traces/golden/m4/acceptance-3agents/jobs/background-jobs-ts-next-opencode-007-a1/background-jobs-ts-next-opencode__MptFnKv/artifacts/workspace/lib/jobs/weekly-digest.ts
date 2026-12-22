import { getUsers, type User } from "@/lib/db";
import { sendMail, type Mail } from "@/lib/mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function buildDigest(user: User, allUsers: User[], newMembers: User[]): Mail {
  const firstName = user.name.split(" ")[0];
  const others = newMembers.filter((u) => u.id !== user.id);
  const summary =
    others.length === 0
      ? "No new members joined this week."
      : `${others.length} new member${others.length === 1 ? "" : "s"} joined this week:`;

  const text = [
    `Hi ${firstName},`,
    "",
    `Here's your weekly Acme digest. Your workspace has ${allUsers.length} members.`,
    "",
    summary,
    ...others.map((u) => `  - ${u.name}`),
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(firstName)},</p>`,
    `<p>Here's your weekly Acme digest. Your workspace has ${allUsers.length} members.</p>`,
    `<p>${summary}</p>`,
    others.length ? `<ul>${others.map((u) => `<li>${escapeHtml(u.name)}</li>`).join("")}</ul>` : "",
    "<p>— The Acme team</p>",
  ].join("");

  return { to: user.email, subject: "Your weekly Acme digest", text, html };
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => new Date(u.createdAt).getTime() >= since);

  // Send individually so one bad address doesn't stop everyone else's digest.
  const results = await Promise.allSettled(
    users.map((user) => sendMail(buildDigest(user, users, newMembers))),
  );

  const failed = results.flatMap((r, i) => (r.status === "rejected" ? [{ user: users[i], reason: r.reason }] : []));
  for (const { user, reason } of failed) {
    console.error(`[weekly-digest] failed to email ${user.email}:`, reason);
  }
  console.log(`[weekly-digest] sent ${users.length - failed.length}/${users.length}`);

  if (failed.length > 0) {
    throw new Error(`weekly digest failed for ${failed.length} of ${users.length} users`);
  }
}
