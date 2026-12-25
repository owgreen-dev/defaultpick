export type EmailMessage = {
  to: string;
  subject: string;
  text: string;
  html: string;
  /** Resend deduplicates sends with the same key (24h), making retries safe. */
  idempotencyKey?: string;
};

/**
 * Sends an email through the configured provider.
 *
 * - If RESEND_API_KEY is set, sends through Resend (https://resend.com).
 *   EMAIL_FROM must also be set, and its domain must be verified in Resend.
 * - Otherwise, outside production, prints the email to the server log.
 * - In production without RESEND_API_KEY, throws so a missing config doesn't go unnoticed.
 */
export async function sendEmail(message: EmailMessage): Promise<void> {
  const apiKey = process.env.RESEND_API_KEY;

  if (!apiKey) {
    if (process.env.NODE_ENV === "production") {
      throw new Error("RESEND_API_KEY is not set; cannot send email in production");
    }
    console.info(
      `[email] RESEND_API_KEY not set; not sending.\nTo: ${message.to}\nSubject: ${message.subject}\n\n${message.text}`,
    );
    return;
  }

  const from = process.env.EMAIL_FROM;
  if (!from) {
    throw new Error("EMAIL_FROM is not set (e.g. 'Acme <hello@acme.com>')");
  }

  const { idempotencyKey, ...email } = message;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
      ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
    },
    body: JSON.stringify({ from, ...email, to: [email.to] }),
    signal: AbortSignal.timeout(10_000),
  });

  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`Resend API error ${res.status}: ${body}`);
  }
}
