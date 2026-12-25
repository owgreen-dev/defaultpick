import type { User } from "../db";
import { sendEmail } from "./send";

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";
  const firstName = user.name.split(/\s+/)[0] || user.name;

  await sendEmail({
    to: user.email,
    subject: "Welcome to Acme",
    idempotencyKey: `welcome/${user.id}`,
    text: `Hi ${firstName},\n\nWelcome to Acme! Your account is ready.\n\nGet started: ${appUrl}\n\n— The Acme team`,
    html: `<p>Hi ${escapeHtml(firstName)},</p>
<p>Welcome to Acme! Your account is ready.</p>
<p><a href="${escapeHtml(appUrl)}">Get started</a></p>
<p>— The Acme team</p>`,
  });
}
