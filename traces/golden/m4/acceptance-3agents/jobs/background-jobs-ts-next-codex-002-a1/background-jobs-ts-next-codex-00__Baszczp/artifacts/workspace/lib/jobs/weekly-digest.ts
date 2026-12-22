import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(
  deliver = sendMail,
  now = Date.now(),
): Promise<void> {
  const users = await getUsers();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const timestamp = Date.parse(createdAt);
    return timestamp >= start && timestamp < now;
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "Here's your Acme workspace update.",
          `Total members: ${users.length}\nNew members in the past seven days: ${joined}`,
        ].join("\n\n"),
      });
    } catch (cause) {
      failures.push(new Error(`Digest failed for user ${user.id}`, { cause }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} of ${users.length} digests failed`);
  }
  console.log(`Sent ${users.length} weekly digests`);
}
