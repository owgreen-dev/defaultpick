import type { User } from "../db";
import { sendEmail } from "./send";

export async function sendWelcomeEmail(user: User): Promise<void> {
  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme",
    text: `Hi ${user.name},\n\nWelcome to Acme! You're now a member of your team's workspace. Open Acme to see who else is on your team.\n\nThe Acme team`,
  }, `welcome/${user.id}`);
}
