/**
 * Minimal email transport.
 *
 * - If RESEND_API_KEY is set, mail is sent through Resend's HTTP API
 *   (https://resend.com/docs/api-reference/emails/send-email).
 * - Otherwise, outside production, the message is logged to the console so
 *   local development works without credentials.
 * - In production without RESEND_API_KEY, sending throws, so a missing config
 *   is noticed instead of silently dropping mail.
 *
 * To switch providers, replace the body of `sendEmail`; callers only depend
 * on the `EmailMessage` shape.
 */
export type EmailMessage = {
  to: string;
  subject: string;
  text: string;
  html: string;
};

export async function sendEmail(message: EmailMessage): Promise<void> {
  const apiKey = process.env.RESEND_API_KEY;

  if (!apiKey) {
    if (process.env.NODE_ENV === "production") {
      throw new Error("RESEND_API_KEY is not set; cannot send email in production");
    }
    console.info(
      `[email:dev] To: ${message.to}\nSubject: ${message.subject}\n\n${message.text}`,
    );
    return;
  }

  const from = process.env.EMAIL_FROM;
  if (!from) throw new Error("EMAIL_FROM is not set (e.g. 'Acme <hello@acme.com>')");

  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ from, ...message, to: [message.to] }),
    signal: AbortSignal.timeout(10_000),
  });
  if (!res.ok) {
    throw new Error(`Email provider returned ${res.status}: ${await res.text()}`);
  }
}
