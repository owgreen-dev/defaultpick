import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(deliver = sendMail): Promise<void> {
  const users = await getUsers();
  const now = Date.now();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < now;
  }).length;
  const summary = `Workspace members: ${users.length}\nNew members in the past 7 days: ${joined}`;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\nHere's your weekly Acme update.\n\n${summary}\n`,
      });
    } catch (cause) {
      failures.push(new Error(`Digest failed for user ${user.id}`, { cause }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} of ${users.length} digests failed`);
  }
}
