/**
 * Email delivery. Callers build an `EmailMessage` and hand it to an
 * `EmailTransport`; `getEmailTransport()` picks the transport from env.
 *
 *   EMAIL_TRANSPORT  "resend" | "console"   (default: "resend" in production, "console" otherwise)
 *   RESEND_API_KEY   required for the resend transport
 *   EMAIL_FROM       e.g. "Acme <hello@acme.com>"; required for the resend transport
 */

export type EmailMessage = {
  to: string;
  subject: string;
  html: string;
  text: string;
  /** Provider-side dedupe key; retries with the same key send at most once. */
  idempotencyKey?: string;
  tags?: Record<string, string>;
};

export type SendResult = { id: string };

export interface EmailTransport {
  send(message: EmailMessage): Promise<SendResult>;
}

export class EmailSendError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    readonly retryable = false,
  ) {
    super(message);
    this.name = "EmailSendError";
  }
}

type ResendOptions = {
  apiKey: string;
  from: string;
  fetch?: typeof fetch;
  timeoutMs?: number;
  maxAttempts?: number;
  /** Base backoff between retries; doubled each attempt. */
  retryDelayMs?: number;
};

/** Sends via the Resend HTTP API (https://resend.com/docs/api-reference/emails/send-email). */
export class ResendTransport implements EmailTransport {
  private readonly fetch: typeof fetch;
  private readonly timeoutMs: number;
  private readonly maxAttempts: number;
  private readonly retryDelayMs: number;

  constructor(private readonly opts: ResendOptions) {
    if (!opts.apiKey) throw new Error("ResendTransport: apiKey is required");
    if (!opts.from) throw new Error("ResendTransport: from is required");
    this.fetch = opts.fetch ?? globalThis.fetch;
    this.timeoutMs = opts.timeoutMs ?? 10_000;
    this.maxAttempts = opts.maxAttempts ?? 3;
    this.retryDelayMs = opts.retryDelayMs ?? 500;
  }

  async send(message: EmailMessage): Promise<SendResult> {
    const body = JSON.stringify({
      from: this.opts.from,
      to: [message.to],
      subject: message.subject,
      html: message.html,
      text: message.text,
      tags: message.tags
        ? Object.entries(message.tags).map(([name, value]) => ({ name, value }))
        : undefined,
    });
    const headers: Record<string, string> = {
      Authorization: `Bearer ${this.opts.apiKey}`,
      "Content-Type": "application/json",
    };
    // Only retry when the provider can dedupe; otherwise a timeout after
    // acceptance could deliver the email twice.
    if (message.idempotencyKey) headers["Idempotency-Key"] = message.idempotencyKey;
    const attempts = message.idempotencyKey ? this.maxAttempts : 1;

    let lastError: EmailSendError | undefined;
    for (let attempt = 1; attempt <= attempts; attempt++) {
      try {
        return await this.attempt(body, headers);
      } catch (err) {
        lastError =
          err instanceof EmailSendError
            ? err
            : new EmailSendError(`network error: ${(err as Error).message}`, undefined, true);
        if (!lastError.retryable || attempt === attempts) break;
        await sleep(this.retryDelayMs * 2 ** (attempt - 1));
      }
    }
    throw lastError!;
  }

  private async attempt(body: string, headers: Record<string, string>): Promise<SendResult> {
    const res = await this.fetch("https://api.resend.com/emails", {
      method: "POST",
      headers,
      body,
      signal: AbortSignal.timeout(this.timeoutMs),
    });
    if (res.ok) {
      const data = (await res.json()) as { id?: string };
      return { id: data.id ?? "" };
    }
    // Error bodies don't echo the API key, but cap length to keep logs sane.
    const detail = (await res.text().catch(() => "")).slice(0, 500);
    const retryable = res.status === 429 || res.status >= 500;
    throw new EmailSendError(`Resend responded ${res.status}: ${detail}`, res.status, retryable);
  }
}

/** Development transport: logs instead of sending. Never used in production by default. */
export class ConsoleTransport implements EmailTransport {
  async send(message: EmailMessage): Promise<SendResult> {
    console.info(`[email] to=${message.to} subject=${JSON.stringify(message.subject)}\n${message.text}`);
    return { id: `console-${Date.now()}` };
  }
}

let cached: EmailTransport | undefined;

export function getEmailTransport(env: NodeJS.ProcessEnv = process.env): EmailTransport {
  if (env === process.env && cached) return cached;
  const kind = env.EMAIL_TRANSPORT ?? (env.NODE_ENV === "production" ? "resend" : "console");
  let transport: EmailTransport;
  switch (kind) {
    case "resend":
      if (!env.RESEND_API_KEY || !env.EMAIL_FROM) {
        throw new Error("Email misconfigured: RESEND_API_KEY and EMAIL_FROM must be set");
      }
      transport = new ResendTransport({ apiKey: env.RESEND_API_KEY, from: env.EMAIL_FROM });
      break;
    case "console":
      transport = new ConsoleTransport();
      break;
    default:
      throw new Error(`Unknown EMAIL_TRANSPORT: ${kind}`);
  }
  if (env === process.env) cached = transport;
  return transport;
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
