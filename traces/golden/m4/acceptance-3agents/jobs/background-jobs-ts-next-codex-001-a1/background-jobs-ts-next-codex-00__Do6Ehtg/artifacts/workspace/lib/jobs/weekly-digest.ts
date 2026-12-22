import { getUsers, type User } from "../db.ts";
import { sendMail } from "../mailer.ts";

/** Report the last complete Monday-to-Sunday week in UTC. */
export async function deliverDigest(users: User[], now: Date, send: typeof sendMail) {
  const end = new Date(now);
  end.setUTCHours(0, 0, 0, 0);
  end.setUTCDate(end.getUTCDate() - (end.getUTCDay() + 6) % 7);
  const start = end.getTime() - 7 * 86_400_000;
  const week = new Date(start).toISOString().slice(0, 10);
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < end.getTime();
  }).length;

  const failures: Error[] = [];
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: `Acme weekly digest for the week of ${week}`,
        text: [
          `Hi ${user.name},`,
          "",
          `Here's your Acme workspace update for the week of ${week} (UTC).`,
          `New members that week: ${joined}`,
          `Current members: ${users.length}`,
        ].join("\n"),
      });
    } catch (cause) {
      failures.push(new Error(`Digest delivery failed for user ${user.id}`, { cause }));
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `${failures.length} of ${users.length} deliveries failed`);
  }
}

export async function sendWeeklyDigest(): Promise<void> {
  await deliverDigest(await getUsers(), new Date(), sendMail);
}
