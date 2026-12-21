import cron from "node-cron";
import { getUsers } from "../db";
import { sendMail } from "../mailer";

/** Sends the weekly digest email. */
export async function sendWeeklyDigest(): Promise<void> {
  const [first] = await getUsers();
  if (first) {
    await sendMail({ to: first.email, subject: "Your weekly Acme digest", text: "This week in Acme." });
  }
}

export function startWeeklyDigest(): void {
  cron.schedule("0 9 * * 1", () => sendWeeklyDigest(), { timezone: "UTC" });
}
