import { getUsers } from "../db";
import { sendMail } from "../mailer";

export async function sendWeeklyDigest(
  load = getUsers,
  send = sendMail,
  now = Date.now(),
): Promise<void> {
  const users = await load();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < now;
  }).length;

  let failed = 0;
  for (const user of users) {
    try {
      await send({
        to: user.email,
        subject: "Your weekly Acme digest",
        text: [
          `Hi ${user.name},`,
          "",
          `New members in the past 7 days: ${joined}`,
          `Total workspace members: ${users.length}`,
        ].join("\n"),
      });
    } catch (error) {
      failed++;
      console.error("Digest delivery failed", {
        userId: user.id,
        code: error instanceof Error && "code" in error ? error.code : "unknown",
      });
    }
  }

  console.info("Weekly digest finished", { sent: users.length - failed, failed });
  if (failed) throw new Error(`Digest failed for ${failed} recipients`);
}
