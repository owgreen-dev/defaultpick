import { getUsers, type User } from "@/lib/db";
import { sendMail, type Mail } from "@/lib/mailer";
import type { JobContext } from "@/lib/jobs/types";

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

/** Builds the digest email for one recipient. Pure, so it is easy to test. */
export function buildDigest(recipient: User, users: User[], now: Date): Mail {
  const since = new Date(now.getTime() - WEEK_MS);
  const newMembers = users.filter((u) => {
    const created = new Date(u.createdAt);
    return created > since && created <= now;
  });

  const lines = [
    `Hi ${recipient.name},`,
    "",
    `Here's what happened in Acme this week (${since.toDateString()} – ${now.toDateString()}):`,
    "",
    `- Total members: ${users.length}`,
    `- New members this week: ${newMembers.length}`,
    ...newMembers.map((u) => `  - ${u.name}`),
    "",
    "— The Acme team",
  ];

  return { to: recipient.email, subject: "Your weekly Acme digest", text: lines.join("\n") };
}

/**
 * Sends the weekly digest email to every user.
 * One failed recipient does not stop the others; the job throws at the end if any failed.
 */
export async function sendWeeklyDigest(ctx: JobContext): Promise<void> {
  const users = await getUsers();
  const failures: string[] = [];

  for (const user of users) {
    const mail = buildDigest(user, users, ctx.now);
    if (ctx.dryRun) {
      ctx.log(`[dry-run] would send to ${mail.to}:\n${mail.text}\n`);
      continue;
    }
    try {
      await sendMail(mail);
      ctx.log(`sent to ${mail.to}`);
    } catch (err) {
      failures.push(mail.to);
      ctx.log(`failed to send to ${mail.to}: ${err instanceof Error ? err.message : String(err)}`);
    }
  }

  ctx.log(`weekly digest: ${users.length - failures.length}/${users.length} recipients processed`);
  if (failures.length > 0) {
    throw new Error(`weekly digest failed for ${failures.length} recipient(s): ${failures.join(", ")}`);
  }
}
