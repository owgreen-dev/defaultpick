export type EmailMessage = {
  to: string;
  subject: string;
  html: string;
  text: string;
  /**
   * Stable key for this logical message. Providers that support it use it to
   * drop duplicate sends when a request is retried.
   */
  idempotencyKey?: string;
};

export type SendResult = { id: string };

export interface EmailTransport {
  readonly name: string;
  send(message: EmailMessage): Promise<SendResult>;
}

export class EmailSendError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "EmailSendError";
  }
}

/** Prints emails to stdout instead of sending them. For local dev and tests. */
export function createLogTransport(log: (line: string) => void = console.log): EmailTransport {
  let counter = 0;
  return {
    name: "log",
    async send(message) {
      const id = `log-${++counter}`;
      log(`[email:${id}] to=${message.to} subject=${JSON.stringify(message.subject)}\n${message.text}`);
      return { id };
    },
  };
}

type ResendOptions = {
  apiKey: string;
  from: string;
  /** Request timeout in ms. */
  timeoutMs?: number;
  fetch?: typeof fetch;
};

/** Sends through the Resend HTTP API (https://resend.com/docs/api-reference/emails/send-email). */
export function createResendTransport({
  apiKey,
  from,
  timeoutMs = 10_000,
  fetch: fetchImpl = fetch,
}: ResendOptions): EmailTransport {
  return {
    name: "resend",
    async send(message) {
      const headers: Record<string, string> = {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      };
      if (message.idempotencyKey) headers["Idempotency-Key"] = message.idempotencyKey;

      const res = await fetchImpl("https://api.resend.com/emails", {
        method: "POST",
        headers,
        body: JSON.stringify({
          from,
          to: [message.to],
          subject: message.subject,
          html: message.html,
          text: message.text,
        }),
        signal: AbortSignal.timeout(timeoutMs),
      });

      if (!res.ok) {
        // Body holds the provider's error description; never includes our API key.
        const detail = await res.text().catch(() => "");
        throw new EmailSendError(`Resend responded ${res.status}: ${detail.slice(0, 500)}`, res.status);
      }

      const body = (await res.json()) as { id?: string };
      if (!body.id) throw new EmailSendError("Resend response did not include an email id");
      return { id: body.id };
    },
  };
}

function requireEnv(env: NodeJS.ProcessEnv, key: string): string {
  const value = env[key]?.trim();
  if (!value) throw new Error(`${key} must be set when EMAIL_TRANSPORT=resend`);
  return value;
}

/**
 * Builds the transport configured by EMAIL_TRANSPORT ("log" or "resend").
 * Defaults to "log" outside production; in production it must be set
 * explicitly so emails are never silently dropped.
 */
export function transportFromEnv(env: NodeJS.ProcessEnv = process.env): EmailTransport {
  const kind = env.EMAIL_TRANSPORT?.trim() || (env.NODE_ENV === "production" ? undefined : "log");

  switch (kind) {
    case "log":
      return createLogTransport();
    case "resend":
      return createResendTransport({
        apiKey: requireEnv(env, "RESEND_API_KEY"),
        from: requireEnv(env, "EMAIL_FROM"),
      });
    case undefined:
      throw new Error("EMAIL_TRANSPORT must be set in production (\"resend\" or \"log\")");
    default:
      throw new Error(`Unknown EMAIL_TRANSPORT "${kind}" (expected "log" or "resend")`);
  }
}

let cached: EmailTransport | undefined;

/** Process-wide transport, created lazily from the environment. */
export function getTransport(): EmailTransport {
  cached ??= transportFromEnv();
  return cached;
}
