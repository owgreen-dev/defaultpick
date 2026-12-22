import { getUsers } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(send = sendMail, now = Date.now()): Promise<void> {
  const users = await getUsers();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(user => {
    const created = Date.parse(user.createdAt);
    return created >= start && created < now;
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\nYour workspace this week\nTotal members: ${users.length}\nNew members in the last 7 days: ${joined}\n`,
      });
    } catch (cause) {
      failures.push(new Error(`Digest failed for user ${user.id}`, { cause }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} digest deliveries failed`);
  }
}
