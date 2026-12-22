import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email to every user. */
export async function sendWeeklyDigest(send = sendMail, now = Date.now()): Promise<void> {
  const users = await getUsers();
  const weekStart = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time > weekStart && time <= now;
  }).length;

  const failures: unknown[] = [];
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "",
          `Your Acme workspace has ${users.length} member${users.length === 1 ? "" : "s"}.`,
          `${joined} new member${joined === 1 ? "" : "s"} joined in the last 7 days.`,
        ].join("\n"),
      });
    } catch (error) {
      failures.push(error);
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `Failed to send ${failures.length} weekly digests`);
  }
}
