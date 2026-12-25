import { getUsers } from "../db.ts";
import { sendMail } from "../mailer.ts";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  const now = Date.now();
  const weekAgo = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const created = Date.parse(createdAt);
    return created > weekAgo && created <= now;
  }).length;

  // Limit SMTP concurrency to one and keep going after individual failures.
  let failures = 0;
  for (const user of users) {
    try {
      await sendMail({
        to: user.email,
        subject: "Your weekly Acme summary",
        text: `Hi ${user.name},\n\nWorkspace members: ${users.length}\nJoined in the last 7 days: ${joined}\n`,
      });
    } catch (error) {
      failures++;
      console.error("Weekly digest delivery failed for user", user.id, error);
    }
  }

  if (failures) {
    throw new Error(`Weekly digest failed for ${failures} of ${users.length} users`);
  }
}
