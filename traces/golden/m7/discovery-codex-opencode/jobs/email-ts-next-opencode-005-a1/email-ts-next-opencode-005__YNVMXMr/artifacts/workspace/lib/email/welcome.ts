import type { User } from "../db";
import { sendEmail, type EmailMessage } from "./transport";

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function appUrl(): string {
  const url = process.env.APP_URL;
  if (url) return url;
  if (process.env.NODE_ENV === "production") throw new Error("APP_URL must be set in production");
  return "http://localhost:3000";
}

/** Builds the welcome email without sending it. */
export function renderWelcomeEmail(user: User): EmailMessage {
  const url = appUrl();
  const firstName = user.name.split(" ")[0] || user.name;

  const text = [
    `Hi ${firstName},`,
    "",
    "Welcome to Acme! Your workspace account is ready.",
    "",
    `Get started: ${url}`,
    "",
    "— The Acme team",
  ].join("\n");

  const html = `<!doctype html>
<html>
  <body style="font-family: -apple-system, Segoe UI, Roboto, sans-serif; line-height: 1.5; color: #111;">
    <p>Hi ${escapeHtml(firstName)},</p>
    <p>Welcome to Acme! Your workspace account is ready.</p>
    <p><a href="${escapeHtml(url)}">Get started</a></p>
    <p>— The Acme team</p>
  </body>
</html>`;

  return {
    to: user.email,
    subject: "Welcome to Acme",
    html,
    text,
    idempotencyKey: `welcome/${user.id}`,
  };
}

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  await sendEmail(renderWelcomeEmail(user));
}
