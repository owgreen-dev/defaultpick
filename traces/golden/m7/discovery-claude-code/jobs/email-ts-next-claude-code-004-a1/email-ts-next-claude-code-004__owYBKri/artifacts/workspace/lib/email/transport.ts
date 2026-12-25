/**
 * Email transport layer. App code calls `sendEmail()`; the provider is chosen
 * by the EMAIL_PROVIDER env var so it can be swapped without touching callers.
 *
 *   EMAIL_PROVIDER=console  Logs emails to stdout instead of sending (default outside production).
 *   EMAIL_PROVIDER=resend   Sends via the Resend HTTP API (requires RESEND_API_KEY).
 *
 * To add a provider, implement `EmailTransport` and register it in `createTransport()`.
 */

export type EmailMessage = {
  to: string;
  subject: string;
  html: string;
  text: string;
  /** Lets the provider de-duplicate retries of the same logical email. */
  idempotencyKey?: string;
};

export interface EmailTransport {
  send(message: EmailMessage & { from: string }): Promise<void>;
}

const consoleTransport: EmailTransport = {
  async send(message) {
    console.log(
      [
        "[email:console] not sent (EMAIL_PROVIDER=console)",
        `From: ${message.from}`,
        `To: ${message.to}`,
        `Subject: ${message.subject}`,
        "",
        message.text,
      ].join("\n"),
    );
  },
};

function resendTransport(apiKey: string): EmailTransport {
  return {
    async send({ from, to, subject, html, text, idempotencyKey }) {
      const res = await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${apiKey}`,
          "Content-Type": "application/json",
          ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
        },
        body: JSON.stringify({ from, to: [to], subject, html, text }),
        signal: AbortSignal.timeout(10_000),
      });
      if (!res.ok) {
        const body = await res.text().catch(() => "");
        throw new Error(`Resend API error ${res.status}: ${body}`);
      }
    },
  };
}

function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Email is misconfigured: ${name} is not set`);
  return value;
}

function createTransport(): EmailTransport {
  const provider =
    process.env.EMAIL_PROVIDER ?? (process.env.NODE_ENV === "production" ? undefined : "console");

  switch (provider) {
    case "console":
      return consoleTransport;
    case "resend":
      return resendTransport(requireEnv("RESEND_API_KEY"));
    case undefined:
      // Fail loudly rather than silently dropping email in production.
      throw new Error("Email is misconfigured: EMAIL_PROVIDER must be set in production");
    default:
      throw new Error(`Email is misconfigured: unknown EMAIL_PROVIDER "${provider}"`);
  }
}

let transport: EmailTransport | undefined;

/** Sends a single transactional email. Throws if the provider rejects it. */
export async function sendEmail(message: EmailMessage): Promise<void> {
  transport ??= createTransport();
  await transport.send({ ...message, from: requireEnv("EMAIL_FROM") });
}
