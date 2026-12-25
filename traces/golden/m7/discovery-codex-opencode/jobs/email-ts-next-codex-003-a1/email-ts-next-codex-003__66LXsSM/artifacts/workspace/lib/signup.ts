import { addMember } from "./db";
import { sendWelcomeEmail } from "./email/welcome";

export async function signup(form: FormData) {
  const name = form.get("name")?.toString().trim();
  const email = form.get("email")?.toString().trim().toLowerCase();
  if (!name || name.length > 100 || /[\r\n]/.test(name) ||
      !email || email.length > 254 || !/^[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(email)) {
    return "Enter a name and a valid email address.";
  }

  const user = await addMember(name, email);
  if (!user) return "This email is already registered.";
  try {
    await sendWelcomeEmail(user);
    return "Welcome to Acme!";
  } catch (error) {
    console.error("Welcome email failed for member", user.id, error);
    return "You joined Acme, but we couldn't confirm delivery of your welcome email.";
  }
}
