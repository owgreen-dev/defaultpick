import type { User } from "../db";
import { sendEmail } from "./transport";

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function renderWelcomeEmail(user: User, appUrl: string) {
  const firstName = user.name.split(" ")[0] || user.name;
  const subject = "Welcome to Acme";
  const text = [
    `Hi ${firstName},`,
    "",
    "Welcome to Acme! Your account is ready.",
    "",
    `Get started: ${appUrl}`,
    "",
    "— The Acme team",
  ].join("\n");
  const html = `<!doctype html>
<html>
  <body style="font-family: -apple-system, Segoe UI, Roboto, sans-serif; color: #111; line-height: 1.5;">
    <p>Hi ${escapeHtml(firstName)},</p>
    <p>Welcome to Acme! Your account is ready.</p>
    <p><a href="${escapeHtml(appUrl)}">Get started</a></p>
    <p>— The Acme team</p>
  </body>
</html>`;
  return { subject, text, html };
}

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";
  await sendEmail({
    to: user.email,
    ...renderWelcomeEmail(user, appUrl),
    // Retrying a failed signup hook won't send the user a second welcome email.
    idempotencyKey: `welcome/${user.id}`,
  });
}
