import { getUsers } from "../lib/db";
import { sendWelcomeEmail } from "../lib/email/welcome";

const idOrEmail = process.argv[2];
if (!idOrEmail) {
  console.error("Usage: npm run email:welcome -- <user id or email>");
  process.exit(1);
}

const users = await getUsers();
const user = users.find((u) => u.id === idOrEmail || u.email === idOrEmail);
if (!user) {
  console.error(`No user with id or email "${idOrEmail}"`);
  process.exit(1);
}

await sendWelcomeEmail(user);
console.log(`Welcome email sent to ${user.email}`);
