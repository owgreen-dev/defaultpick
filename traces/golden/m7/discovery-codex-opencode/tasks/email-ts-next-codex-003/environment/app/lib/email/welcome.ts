import type { User } from "../db";

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  throw new Error(`not implemented (welcome email for ${user.email})`);
}
