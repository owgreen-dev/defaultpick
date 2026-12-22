import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Send individual messages and report delivery failures after trying everyone. */
export async function sendWeeklyDigest({
  loadUsers = getUsers,
  deliver = sendMail,
  now = Date.now(),
} = {}): Promise<void> {
  const members = await loadUsers();
  const start = now - 7 * 24 * 60 * 60 * 1000;
  const joined = members.filter(({ createdAt }) => {
    const timestamp = Date.parse(createdAt);
    return timestamp >= start && timestamp < now;
  }).length;

  const failures: unknown[] = [];
  for (const member of members) {
    try {
      await deliver({
        to: member.email,
        subject: "Your weekly Acme digest",
        text: `Hi ${member.name},\n\nYour workspace has ${members.length} members.\nNew members in the past 7 days: ${joined}.\n`,
      });
    } catch (error) {
      failures.push(error);
    }
  }
  if (failures.length) {
    throw new AggregateError(failures, `Failed to send ${failures.length} weekly digests`);
  }
}
