import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Load a fresh snapshot each week and deliver one private email per user. */
export async function sendWeeklyDigest(load = getUsers, send = sendMail): Promise<void> {
  const users = await load();
  const now = Date.now();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const date = Date.parse(createdAt);
    return date > start && date <= now;
  }).length;

  // Keep SMTP concurrency bounded and continue after individual failures.
  let failed = 0;
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "Here's your weekly workspace update.",
          `Total members: ${users.length}\nNew members in the past 7 days: ${joined}`,
        ].join("\n\n"),
      });
    } catch {
      console.error("Digest delivery failed for user", user.id);
      failed++;
    }
  }
  if (failed) throw new Error(`Digest delivery failed for ${failed} of ${users.length} users`);
}
