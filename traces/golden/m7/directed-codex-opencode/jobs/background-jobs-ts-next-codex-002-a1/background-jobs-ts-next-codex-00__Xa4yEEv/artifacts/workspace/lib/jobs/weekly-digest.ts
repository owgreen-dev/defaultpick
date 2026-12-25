import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  const now = Date.now();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const timestamp = Date.parse(createdAt);
    return timestamp >= start && timestamp < now;
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await sendMail({
        to: user.email,
        subject: "Your Acme weekly digest",
        text: `Hi ${user.name},\n\nIn the past week, ${joined} new ${joined === 1 ? "member" : "members"} joined your workspace.\nTotal members: ${users.length}\n`,
      });
    } catch (cause) {
      failures.push(new Error(`Digest delivery failed for user ${user.id}`, { cause }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, "Weekly digest delivery failures");
  }
}
