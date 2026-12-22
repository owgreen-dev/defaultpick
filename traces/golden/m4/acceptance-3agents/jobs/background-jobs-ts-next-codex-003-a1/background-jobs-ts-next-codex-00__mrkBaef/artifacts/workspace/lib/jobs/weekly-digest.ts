import { getUsers } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(deliver = sendMail, now = Date.now()): Promise<void> {
  const users = await getUsers();
  const start = now - 7 * 86_400_000;
  const joined = users.filter(user => {
    const date = Date.parse(user.createdAt);
    return date >= start && date < now;
  });
  const summary = [
    `Workspace members: ${users.length}`,
    `Joined in the past seven days: ${joined.length}`,
    ...joined.map(user => `- ${user.name}`),
  ].join("\n");

  const failures: unknown[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\n${summary}\n`,
      });
    } catch (error) {
      failures.push(error);
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} digest deliveries failed`);
  }
}
