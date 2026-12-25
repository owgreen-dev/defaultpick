import type { User } from "../db";

const RESEND_API_URL = "https://api.resend.com/emails";

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function renderWelcomeEmail(user: User): { subject: string; html: string; text: string } {
  const firstName = user.name.split(" ")[0] || user.name;
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";
  const subject = "Welcome to Acme!";
  const text = [
    `Hi ${firstName},`,
    "",
    "Thanks for signing up for Acme. Your workspace is ready.",
    "",
    `Get started: ${appUrl}`,
    "",
    "— The Acme team",
  ].join("\n");
  const html = `<p>Hi ${escapeHtml(firstName)},</p>
<p>Thanks for signing up for Acme. Your workspace is ready.</p>
<p><a href="${escapeHtml(appUrl)}">Get started</a></p>
<p>— The Acme team</p>`;
  return { subject, html, text };
}

/**
 * Sends the welcome email to a user who just signed up, via Resend.
 * Without RESEND_API_KEY (e.g. local dev) the email is logged instead of sent.
 */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const { subject, html, text } = renderWelcomeEmail(user);
  const apiKey = process.env.RESEND_API_KEY;

  if (!apiKey) {
    console.info(`[email] RESEND_API_KEY not set; would send "${subject}" to ${user.email}:\n${text}`);
    return;
  }

  const res = await fetch(RESEND_API_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
      // Prevents duplicate emails if the request is retried.
      "Idempotency-Key": `welcome-${user.id}`,
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM ?? "Acme <onboarding@resend.dev>",
      to: [user.email],
      subject,
      html,
      text,
    }),
  });

  if (!res.ok) {
    throw new Error(`Resend API error ${res.status}: ${await res.text()}`);
  }
}
