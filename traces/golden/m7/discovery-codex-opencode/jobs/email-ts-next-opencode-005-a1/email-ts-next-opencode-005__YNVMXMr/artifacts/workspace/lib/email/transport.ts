export type EmailMessage = {
  to: string;
  subject: string;
  html: string;
  text: string;
  /** Lets the provider drop duplicate sends of the same logical email (e.g. on retries). */
  idempotencyKey?: string;
};

export type EmailTransport = {
  name: string;
  send(message: EmailMessage): Promise<void>;
};

/** Prints emails to stdout instead of sending them. Default outside production. */
const consoleTransport: EmailTransport = {
  name: "console",
  async send(message) {
    console.log(
      [
        "--- email (console transport, not sent) ---",
        `To: ${message.to}`,
        `Subject: ${message.subject}`,
        "",
        message.text,
        "-------------------------------------------",
      ].join("\n"),
    );
  },
};

function resendTransport(apiKey: string, from: string): EmailTransport {
  return {
    name: "resend",
    async send(message) {
      const headers: Record<string, string> = {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      };
      if (message.idempotencyKey) headers["Idempotency-Key"] = message.idempotencyKey;

      const res = await fetch("https://api.resend.com/emails", {
        method: "POST",
        headers,
        body: JSON.stringify({
          from,
          to: [message.to],
          subject: message.subject,
          html: message.html,
          text: message.text,
        }),
        signal: AbortSignal.timeout(10_000),
      });
      if (!res.ok) {
        const body = await res.text().catch(() => "");
        throw new Error(`Resend rejected email to ${message.to}: ${res.status} ${body}`);
      }
    },
  };
}

function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} must be set to send email`);
  return value;
}

/**
 * Picks the transport from EMAIL_TRANSPORT ("console" | "resend").
 * Defaults to "console" in development; production must set it explicitly
 * so a missing config fails loudly instead of silently not sending.
 */
export function getTransport(): EmailTransport {
  const configured = process.env.EMAIL_TRANSPORT;
  const kind = configured ?? (process.env.NODE_ENV === "production" ? undefined : "console");

  switch (kind) {
    case "console":
      return consoleTransport;
    case "resend":
      return resendTransport(requireEnv("RESEND_API_KEY"), requireEnv("EMAIL_FROM"));
    case undefined:
      throw new Error('EMAIL_TRANSPORT must be set in production (e.g. "resend")');
    default:
      throw new Error(`Unknown EMAIL_TRANSPORT "${kind}" (expected "console" or "resend")`);
  }
}

export async function sendEmail(message: EmailMessage): Promise<void> {
  await getTransport().send(message);
}
