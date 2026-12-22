import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

function renderDigest(recipient: User, members: User[], newMembers: User[]): { text: string; html: string } {
  const newList = newMembers.map((u) => `${u.name} (${u.email})`);
  const text = [
    `Hi ${recipient.name},`,
    "",
    "Here's what happened in your Acme workspace this week.",
    "",
    `Members: ${members.length}`,
    `New this week: ${newMembers.length}`,
    ...newList.map((line) => `  - ${line}`),
    "",
    "- The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(recipient.name)},</p>`,
    "<p>Here's what happened in your Acme workspace this week.</p>",
    `<p><strong>Members:</strong> ${members.length}<br><strong>New this week:</strong> ${newMembers.length}</p>`,
    newList.length ? `<ul>${newList.map((line) => `<li>${escapeHtml(line)}</li>`).join("")}</ul>` : "",
    "<p>- The Acme team</p>",
  ].join("");

  return { text, html };
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<void> {
  const users = await getUsers();
  const since = now.getTime() - WEEK_MS;
  const newMembers = users.filter((u) => {
    const created = Date.parse(u.createdAt);
    return created > since && created <= now.getTime();
  });

  // Keep going if one recipient fails so a single bad address doesn't block everyone else.
  const failures: string[] = [];
  for (const user of users) {
    try {
      await sendMail({ to: user.email, subject: "Your weekly Acme digest", ...renderDigest(user, users, newMembers) });
    } catch (err) {
      failures.push(user.email);
      console.error(`[weekly-digest] failed to send to ${user.email}:`, err);
    }
  }

  console.log(`[weekly-digest] sent ${users.length - failures.length}/${users.length}`);
  if (failures.length) {
    throw new Error(`weekly-digest failed for ${failures.length} recipient(s): ${failures.join(", ")}`);
  }
}
