import type { User } from "../db";
import { sendEmail } from "./send";

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme!",
    text: `Hi ${user.name},\n\nWelcome to Acme! Your team workspace is ready.\n\nThe Acme team`,
  }, `welcome/${encodeURIComponent(user.id)}`);
}
