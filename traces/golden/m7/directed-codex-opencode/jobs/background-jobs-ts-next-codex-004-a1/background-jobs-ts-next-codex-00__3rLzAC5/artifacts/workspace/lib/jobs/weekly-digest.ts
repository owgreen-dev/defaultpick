import { getUsers } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(deliver = sendMail, now = Date.now()): Promise<void> {
  const users = await getUsers();
  const since = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= since && time < now;
  });
  const summary = joined.length
    ? `Joined in the past week: ${joined.map(user => user.name).join(", ")}.`
    : "No new members joined in the past week.";

  const failures: unknown[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\nWorkspace members: ${users.length}\n${summary}`,
      });
    } catch (error) {
      failures.push(error);
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `Digest delivery failed for ${failures.length} recipients`);
  }
}
