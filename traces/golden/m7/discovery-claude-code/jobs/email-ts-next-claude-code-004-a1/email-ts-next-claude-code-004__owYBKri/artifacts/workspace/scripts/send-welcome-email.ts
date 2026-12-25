/**
 * Manually send (or preview) the welcome email for an existing user.
 *
 *   npm run email:welcome -- <userId>
 *
 * With the default EMAIL_PROVIDER=console this only prints the email.
 */
import { getUsers } from "../lib/db";
import { sendWelcomeEmail } from "../lib/email/welcome";

const userId = process.argv[2];
if (!userId) {
  console.error("Usage: npm run email:welcome -- <userId>");
  process.exit(1);
}

const user = (await getUsers()).find((u) => u.id === userId);
if (!user) {
  console.error(`No user with id "${userId}"`);
  process.exit(1);
}

await sendWelcomeEmail(user);
console.log(`Welcome email handed to provider for ${user.email}`);
