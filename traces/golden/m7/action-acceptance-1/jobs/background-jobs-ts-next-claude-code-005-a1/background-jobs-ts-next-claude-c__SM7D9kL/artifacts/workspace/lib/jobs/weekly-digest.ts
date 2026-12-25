import { Cron } from "croner";
import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

/** Every Monday at 09:00. Override with DIGEST_CRON / DIGEST_TZ. */
const DIGEST_CRON = process.env.DIGEST_CRON ?? "0 9 * * 1";
const DIGEST_TZ = process.env.DIGEST_TZ ?? "UTC";

function digestFor(user: User) {
  const firstName = user.name.split(" ")[0];
  return {
    to: user.email,
    subject: "Your weekly Acme digest",
    text: `Hi ${firstName},\n\nHere's your weekly digest from Acme.\n\n— The Acme team`,
  };
}

/** Sends the weekly digest email to every user. One failed send doesn't stop the rest. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  const results = await Promise.allSettled(users.map((u) => sendMail(digestFor(u))));

  const failed = results.flatMap((r, i) => (r.status === "rejected" ? [{ user: users[i], reason: r.reason }] : []));
  for (const { user, reason } of failed) {
    console.error(`[weekly-digest] failed to send to ${user.email}:`, reason);
  }
  console.log(`[weekly-digest] sent ${users.length - failed.length}/${users.length}`);
}

// Stored on globalThis so dev-server hot reloads don't register duplicate jobs.
const g = globalThis as typeof globalThis & { __weeklyDigestJob?: Cron };

/** Schedules the weekly digest. Safe to call more than once. */
export function scheduleWeeklyDigest(): Cron {
  g.__weeklyDigestJob ??= new Cron(
    DIGEST_CRON,
    {
      name: "weekly-digest",
      timezone: DIGEST_TZ,
      protect: true, // skip a run if the previous one is still going
      catch: (err) => console.error("[weekly-digest] run failed:", err),
    },
    sendWeeklyDigest,
  );
  return g.__weeklyDigestJob;
}
