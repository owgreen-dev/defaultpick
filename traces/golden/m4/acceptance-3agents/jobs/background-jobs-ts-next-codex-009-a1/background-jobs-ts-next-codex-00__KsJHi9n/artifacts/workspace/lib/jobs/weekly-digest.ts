import { getUsers, type User } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(): Promise<void> {
  await deliverDigest(await getUsers(), sendMail, Date.now());
}

export async function deliverDigest(users: User[], send: typeof sendMail, now: number) {
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < now;
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "",
          `Workspace members: ${users.length}`,
          `New members in the past 7 days: ${joined}`,
        ].join("\n"),
      });
    } catch (cause) {
      failures.push(new Error(`Delivery failed for user ${user.id}`, { cause }));
    }
  }

  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} of ${users.length} digest emails failed`);
  }
}
