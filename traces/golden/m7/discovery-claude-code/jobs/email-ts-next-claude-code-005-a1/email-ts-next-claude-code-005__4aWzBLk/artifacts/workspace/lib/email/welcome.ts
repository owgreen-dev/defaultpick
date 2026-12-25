import type { User } from "../db";
import { getEmailTransport, type EmailTransport, type SendResult } from "./transport";
import { renderWelcomeEmail } from "./templates/welcome";

type Deps = {
  transport?: EmailTransport;
  appUrl?: string;
};

// Deliberately loose: the provider does real validation; this catches obvious junk early.
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * Sends the welcome email to a user who just signed up.
 *
 * Safe to retry: the send is keyed on the user id, so the provider delivers
 * at most one welcome email per user (within its idempotency window).
 * Throws on failure — callers decide whether that should fail signup
 * (usually not: log it, or enqueue a retry).
 */
export async function sendWelcomeEmail(user: User, deps: Deps = {}): Promise<SendResult> {
  if (!EMAIL_RE.test(user.email)) {
    throw new Error(`sendWelcomeEmail: invalid email for user ${user.id}`);
  }
  const appUrl = deps.appUrl ?? resolveAppUrl();
  const transport = deps.transport ?? getEmailTransport();

  const { subject, html, text } = renderWelcomeEmail({
    name: user.name,
    appUrl,
    supportEmail: process.env.SUPPORT_EMAIL,
  });

  return transport.send({
    to: user.email,
    subject,
    html,
    text,
    idempotencyKey: `welcome-email/${user.id}`,
    tags: { category: "welcome" },
  });
}

function resolveAppUrl(): string {
  const url = process.env.APP_URL;
  if (url) return url;
  if (process.env.NODE_ENV === "production") {
    throw new Error("APP_URL must be set in production (used for links in emails)");
  }
  return "http://localhost:3000";
}
