import { after } from "next/server";
import { createUser, DuplicateEmailError } from "@/lib/db";
import { sendWelcomeEmail } from "@/lib/email/welcome";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** POST /api/signup with JSON body { name, email }. Creates the user and sends a welcome email. */
export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return Response.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const { name, email } = (body ?? {}) as Record<string, unknown>;
  if (typeof name !== "string" || !name.trim() || name.length > 200) {
    return Response.json({ error: "name is required" }, { status: 400 });
  }
  if (typeof email !== "string" || !EMAIL_RE.test(email.trim()) || email.length > 320) {
    return Response.json({ error: "A valid email is required" }, { status: 400 });
  }

  let user;
  try {
    user = await createUser({ name, email });
  } catch (err) {
    if (err instanceof DuplicateEmailError) {
      return Response.json({ error: "Email is already registered" }, { status: 409 });
    }
    throw err;
  }

  // Send after the response so signup isn't slowed down or failed by the email provider.
  // `after` is best-effort (no retries; lost if the process stops). For guaranteed
  // delivery, move this into a durable job, see node_modules/next/dist/docs/app/guides/background-jobs.md.
  after(async () => {
    try {
      await sendWelcomeEmail(user);
    } catch (err) {
      console.error(`Failed to send welcome email to user ${user.id}`, err);
    }
  });

  return Response.json({ user }, { status: 201 });
}
