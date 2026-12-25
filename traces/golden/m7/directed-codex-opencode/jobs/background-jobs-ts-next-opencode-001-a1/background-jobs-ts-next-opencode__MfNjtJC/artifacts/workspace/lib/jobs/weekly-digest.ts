import { getUsers, type User } from "../db";
import { sendMail, type Mail } from "../mailer";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  total: number;
  sent: number;
  failed: { userId: string; error: string }[];
};

/**
 * Sends the weekly digest email to every user.
 *
 * Each user is sent to independently, so one bad address or SMTP hiccup does not
 * stop the rest. Failures are collected and returned rather than thrown; callers
 * decide how to report them.
 */
export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => new Date(u.createdAt) >= since);

  const result: DigestResult = { total: users.length, sent: 0, failed: [] };

  // Sequential on purpose: keeps us well under SMTP provider rate limits.
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, { memberCount: users.length, newMembers }));
      result.sent++;
    } catch (err) {
      result.failed.push({ userId: user.id, error: err instanceof Error ? err.message : String(err) });
    }
  }

  return result;
}

type DigestData = { memberCount: number; newMembers: User[] };

export function buildDigest(user: User, { memberCount, newMembers }: DigestData): Mail {
  const others = newMembers.filter((m) => m.id !== user.id);
  const subject = "Your weekly Acme digest";

  const textLines = [
    `Hi ${user.name},`,
    "",
    `Here's what happened in your workspace this week.`,
    "",
    `Members: ${memberCount}`,
    others.length
      ? `New this week:\n${others.map((m) => `  - ${m.name}`).join("\n")}`
      : "No new members joined this week.",
    "",
    "- The Acme team",
  ];

  const html = [
    `<p>Hi ${escapeHtml(user.name)},</p>`,
    `<p>Here's what happened in your workspace this week.</p>`,
    `<p><strong>Members:</strong> ${memberCount}</p>`,
    others.length
      ? `<p><strong>New this week:</strong></p><ul>${others.map((m) => `<li>${escapeHtml(m.name)}</li>`).join("")}</ul>`
      : `<p>No new members joined this week.</p>`,
    `<p>- The Acme team</p>`,
  ].join("\n");

  return { to: user.email, subject, text: textLines.join("\n"), html };
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
