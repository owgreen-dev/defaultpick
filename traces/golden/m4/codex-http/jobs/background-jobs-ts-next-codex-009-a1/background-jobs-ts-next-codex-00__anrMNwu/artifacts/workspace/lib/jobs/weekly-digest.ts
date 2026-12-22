import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(
  loadUsers = getUsers,
  deliver = sendMail,
  now = Date.now(),
): Promise<void> {
  const users = await loadUsers();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < now;
  }).length;

  const failures = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\nHere's your Acme workspace update.\n\nTotal members: ${users.length}\nNew members in the last 7 days: ${joined}\n`,
      });
    } catch (error) {
      failures.push(new Error(`Delivery failed for user ${user.id}`, { cause: error }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} digest deliveries failed`);
  }
}
