import { getUsers } from "../db.ts";
import { sendMail } from "../mailer.ts";

/** Send individual messages and report partial failures to the scheduler. */
export async function sendWeeklyDigest(
  loadUsers = getUsers,
  deliver = sendMail,
  now = new Date(),
): Promise<void> {
  const users = await loadUsers();
  const end = now.getTime();
  const start = end - 7 * 24 * 60 * 60 * 1000;
  const joined = users.filter(({ createdAt }) => {
    const time = Date.parse(createdAt);
    return time >= start && time < end;
  }).length;

  const failed: string[] = [];
  for (const user of users) {
    try {
      await deliver({
        to: user.email,
        subject: "Acme weekly digest",
        text: `Hi ${user.name},\n\nYour Acme workspace has ${users.length} members.\nNew members in the past seven days: ${joined}.\n`,
      });
    } catch (error) {
      failed.push(user.id);
      console.error("Digest delivery failed", user.id, (error as NodeJS.ErrnoException | null)?.code);
    }
  }
  console.log(`Weekly digest sent to ${users.length - failed.length} of ${users.length} members`);
  if (failed.length) throw new Error(`Digest failed for user IDs: ${failed.join(", ")}`);
}
