import { createUser, EmailTakenError } from "@/lib/db";
import { sendWelcomeEmail } from "@/lib/email/welcome";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** POST /api/signup  { name, email } → 201 { user } */
export async function POST(request: Request): Promise<Response> {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return Response.json({ error: "Body must be JSON" }, { status: 400 });
  }

  const { name, email } = (body ?? {}) as { name?: unknown; email?: unknown };
  if (typeof name !== "string" || !name.trim() || name.length > 200) {
    return Response.json({ error: "name is required" }, { status: 400 });
  }
  if (typeof email !== "string" || email.length > 320 || !EMAIL_RE.test(email.trim())) {
    return Response.json({ error: "A valid email is required" }, { status: 400 });
  }

  let user;
  try {
    user = await createUser({ name, email });
  } catch (err) {
    if (err instanceof EmailTakenError) {
      return Response.json({ error: "Email already registered" }, { status: 409 });
    }
    throw err;
  }

  // The account exists at this point; a mail failure shouldn't fail the signup.
  try {
    await sendWelcomeEmail(user);
  } catch (err) {
    console.error(`Failed to send welcome email to user ${user.id}:`, err);
  }

  return Response.json({ user }, { status: 201 });
}
