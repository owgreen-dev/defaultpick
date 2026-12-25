import { createUser } from "@/lib/db";
import { sendWelcomeEmail } from "@/lib/email/welcome";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** POST /api/signup  { name, email } → creates the user and sends a welcome email. */
export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  const name = typeof body?.name === "string" ? body.name.trim() : "";
  const email = typeof body?.email === "string" ? body.email.trim() : "";

  if (!name || !EMAIL_RE.test(email)) {
    return Response.json({ error: "A name and valid email are required." }, { status: 400 });
  }

  let user;
  try {
    user = await createUser({ name, email });
  } catch (err) {
    if (err instanceof Error && err.message === "EMAIL_TAKEN") {
      return Response.json({ error: "That email is already registered." }, { status: 409 });
    }
    throw err;
  }

  // A failed welcome email shouldn't fail the signup — log it and move on.
  try {
    await sendWelcomeEmail(user);
  } catch (err) {
    console.error(`[signup] welcome email failed for ${user.id}:`, err);
  }

  return Response.json({ user }, { status: 201 });
}
