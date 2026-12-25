import { createUser } from "../lib/create-user";
import { getUsers } from "../lib/db";
import { sendWelcomeEmail } from "../lib/email/welcome";

const [action, value, email, ...extra] = process.argv.slice(2);
try {
  if (action === "add" && value && email && !extra.length) {
    await createUser(value, email);
  } else if (action === "retry" && value && !email) {
    const user = (await getUsers()).find(member => member.id === value);
    if (!user) throw new Error("Unknown member ID");
    await sendWelcomeEmail(user);
  } else {
    throw new Error('Usage: npm run member -- add "Full Name" email | retry ID');
  }
  console.log("Welcome email accepted by Resend");
} catch (error) {
  console.error(error);
  process.exitCode = 1;
}
