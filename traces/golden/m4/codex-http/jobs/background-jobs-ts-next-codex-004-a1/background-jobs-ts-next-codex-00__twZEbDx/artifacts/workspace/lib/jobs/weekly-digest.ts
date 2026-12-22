import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(now = new Date(), deliver = sendMail): Promise<void> {
  const users = await getUsers();
  const cutoff = now.getTime() - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time > cutoff && time <= now.getTime();
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "Here's your weekly Acme workspace update.",
          `Current members: ${users.length}\nNew members in the past 7 days: ${joined}`,
        ].join("\n\n"),
      });
    } catch (cause) {
      failures.push(new Error(`Digest delivery failed for user ${user.id}`, { cause }));
    }
  }

  if (failures.length) {
    throw new AggregateError(failures, `Failed to send ${failures.length} of ${users.length} digests`);
  }
}
