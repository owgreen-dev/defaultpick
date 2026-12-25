export type EmailMessage = {
  to: string;
  subject: string;
  text: string;
  html?: string;
};

/**
 * Sends an email using the transport selected by EMAIL_TRANSPORT:
 *
 * - "resend":  delivers via the Resend HTTP API. Requires RESEND_API_KEY and EMAIL_FROM.
 * - "console": logs the message instead of sending it (for local development).
 *
 * If EMAIL_TRANSPORT is unset, defaults to "console" outside production and
 * fails in production so mail is never silently dropped.
 */
export async function sendEmail(message: EmailMessage): Promise<void> {
  const transport =
    process.env.EMAIL_TRANSPORT ?? (process.env.NODE_ENV === "production" ? undefined : "console");

  switch (transport) {
    case "console":
      console.info(
        `[email] to=${message.to} subject=${JSON.stringify(message.subject)}\n${message.text}`,
      );
      return;
    case "resend":
      return sendViaResend(message);
    default:
      throw new Error(
        `Email is not configured: set EMAIL_TRANSPORT to "resend" or "console" (got ${transport ?? "nothing"})`,
      );
  }
}

async function sendViaResend(message: EmailMessage): Promise<void> {
  const apiKey = requireEnv("RESEND_API_KEY");
  const from = requireEnv("EMAIL_FROM");

  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from,
      to: [message.to],
      subject: message.subject,
      text: message.text,
      html: message.html,
    }),
    signal: AbortSignal.timeout(10_000),
  });

  if (!res.ok) {
    const detail = await res.text().catch(() => "");
    throw new Error(`Resend rejected email to ${message.to}: ${res.status} ${detail}`.trim());
  }
}

function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Missing required environment variable ${name}`);
  return value;
}
