import type { User } from "../db";

export async function sendWelcomeEmail(user: User): Promise<void> {
  const { RESEND_API_KEY, WELCOME_FROM } = process.env;
  if (!RESEND_API_KEY || !WELCOME_FROM) {
    throw new Error("Set RESEND_API_KEY and WELCOME_FROM to send welcome emails");
  }

  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${RESEND_API_KEY}`,
      "Content-Type": "application/json",
      "Idempotency-Key": `welcome/${user.id}`,
    },
    body: JSON.stringify({
      from: WELCOME_FROM,
      to: [user.email],
      subject: "Welcome to Acme!",
      text: `Hi ${user.name},\n\nWelcome to Acme! You're now a member of the team workspace.\n\nThe Acme team`,
    }),
    signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error(`Resend returned HTTP ${response.status}`);
}
