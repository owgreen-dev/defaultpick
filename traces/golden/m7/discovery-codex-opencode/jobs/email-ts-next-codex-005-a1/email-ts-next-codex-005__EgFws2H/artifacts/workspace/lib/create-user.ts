import { addUser } from "./db";
import { sendWelcomeEmail } from "./email/welcome";

export async function createUser(name: string, email: string) {
  const user = await addUser(name, email);
  try {
    await sendWelcomeEmail(user);
  } catch (cause) {
    throw new Error(`Member ${user.id} saved, but welcome email unconfirmed`, { cause });
  }
  return user;
}
