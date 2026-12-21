import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends one digest email to every user. Called by the weekly scheduler. */
export async function sendWeeklyDigest(): Promise<void> {
  const users = await getUsers();
  for (const user of users) {
    await sendMail({
      to: user.email,
      subject: "Your weekly Acme digest",
      text: `Hi ${user.name},\n\nHere is what happened in Acme this week.\n`,
    });
  }
}
