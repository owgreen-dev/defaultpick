import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

/**
 * Weekly digest: sends one digest email to every user.
 *
 * Run by `scripts/send-weekly-digest.ts` from whatever schedules the weekly run
 * (OS cron, a container scheduler, a CI cron, ...). Each user is sent
 * independently, so one bad address does not stop the others.
 */

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export type DigestResult = {
  sent: number;
  failed: { email: string; error: string }[];
};

export async function sendWeeklyDigest(now: Date = new Date()): Promise<DigestResult> {
  const users = await getUsers();
  const since = new Date(now.getTime() - WEEK_MS);

  // Members who joined in the last 7 days. Invalid dates compare false and are skipped.
  const newMembers = users.filter((u) => {
    const joined = new Date(u.createdAt);
    return joined >= since && joined <= now;
  });

  const result: DigestResult = { sent: 0, failed: [] };

  // Sequential on purpose: keeps SMTP load predictable for a once-a-week job.
  for (const user of users) {
    try {
      await sendMail(buildDigest(user, users.length, newMembers, since, now));
      result.sent++;
    } catch (err) {
      result.failed.push({
        email: user.email,
        error: err instanceof Error ? err.message : String(err),
      });
    }
  }

  return result;
}

function buildDigest(
  user: User,
  totalMembers: number,
  newMembers: User[],
  since: Date,
  now: Date,
): { to: string; subject: string; text: string; html: string } {
  const period = `${formatDate(since)} to ${formatDate(now)}`;
  const newNames = newMembers.map((m) => m.name);
  const newLine =
    newNames.length === 0 ? "No new members this week." : `New this week: ${newNames.join(", ")}.`;

  const text = [
    `Hi ${user.name},`,
    "",
    `Here's your Acme weekly digest for ${period}.`,
    "",
    `Members: ${totalMembers} in the workspace.`,
    newLine,
    "",
    "— The Acme team",
  ].join("\n");

  const html = [
    `<p>Hi ${escapeHtml(user.name)},</p>`,
    `<p>Here's your Acme weekly digest for ${escapeHtml(period)}.</p>`,
    `<p>Members: ${totalMembers} in the workspace.<br>${escapeHtml(newLine)}</p>`,
    `<p>— The Acme team</p>`,
  ].join("\n");

  return {
    to: user.email,
    subject: `Your Acme weekly digest (${formatDate(now)})`,
    text,
    html,
  };
}

function formatDate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
