import type { User } from "../db";

/** Resend accepts the same idempotency key for 24 hours. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const key = process.env.RESEND_API_KEY;
  const from = process.env.WELCOME_FROM;
  if (!key || !from) throw new Error("Missing RESEND_API_KEY or WELCOME_FROM");

  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    signal: AbortSignal.timeout(5000),
    headers: {
      Authorization: `Bearer ${key}`,
      "Content-Type": "application/json",
      "Idempotency-Key": `welcome/${user.id}`,
    },
    body: JSON.stringify({
      from,
      to: [user.email],
      subject: "Welcome to Acme!",
      text: `Hi ${user.name},\n\nWelcome to Acme! Your team workspace is ready. We're glad you're here.\n\nThe Acme team`,
    }),
  });
  if (!response.ok) throw new Error(`Resend returned HTTP ${response.status}`);
}
