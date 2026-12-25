import { createUser } from "../../../lib/db";
import { sendWelcomeEmail } from "../../../lib/email/welcome";

export async function POST(request: Request) {
  const token = process.env.SIGNUP_TOKEN;
  if (!token || request.headers.get("authorization") !== `Bearer ${token}`) {
    return new Response(null, { status: 401 });
  }

  const body = await request.json().catch(() => null);
  const name = typeof body?.name === "string" && body.name.trim();
  const email = typeof body?.email === "string" && body.email.trim();
  if (!name || name.length > 120 || !email || email.length > 254 ||
      !/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(email)) {
    return new Response(null, { status: 400 });
  }

  const user = await createUser(name, email).catch((error) => {
    if (error.code === "EEXIST") return undefined;
    throw error;
  });
  if (user === undefined) return new Response(null, { status: 503 });
  if (!user) return new Response(null, { status: 409 });

  try {
    await sendWelcomeEmail(user);
  } catch (error) {
    console.error("Welcome email failed", user.id, error instanceof Error ? error.message : "Unknown error");
  }
  return Response.json({ id: user.id }, { status: 201 });
}
