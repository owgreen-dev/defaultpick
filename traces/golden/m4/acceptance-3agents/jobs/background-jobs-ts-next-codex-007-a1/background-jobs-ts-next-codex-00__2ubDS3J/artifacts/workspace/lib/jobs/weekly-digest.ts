import { getUsers } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(
  now = new Date(),
  deliver = sendMail,
): Promise<void> {
  const users = await getUsers();
  const start = now.getTime() - 7 * 86400000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time > start && time <= now.getTime();
  });
  const summary = [
    `Workspace members: ${users.length}`,
    `Joined in the past seven days: ${joined.length}`,
    ...joined.map(({ name }) => `- ${name}`),
  ].join("\n");

  let failures = 0;
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${user.name},\n\n${summary}\n`,
      });
    } catch {
      console.error("Digest delivery failed for user", user.id);
      failures++;
    }
  }
  if (failures) throw new Error(`${failures} digest deliveries failed`);
}
