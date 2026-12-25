import type { User } from "../db";

const RESEND_URL = "https://api.resend.com/emails";

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!,
  );
}

export function welcomeEmailContent(user: User) {
  const firstName = user.name.trim().split(/\s+/)[0] || "there";
  const appUrl = process.env.APP_URL ?? "http://localhost:3000";
  return {
    subject: "Welcome to Acme!",
    text: `Hi ${firstName},\n\nWelcome to Acme — your team workspace is ready.\n\nGet started: ${appUrl}\n\n— The Acme team`,
    html: `<p>Hi ${escapeHtml(firstName)},</p>
<p>Welcome to Acme — your team workspace is ready.</p>
<p><a href="${escapeHtml(appUrl)}">Get started</a></p>
<p>— The Acme team</p>`,
  };
}

/**
 * Sends the welcome email to a user who just signed up, via Resend (https://resend.com).
 *
 * Env:
 *   RESEND_API_KEY  – required to actually send; if unset, the email is logged instead (dev mode)
 *   EMAIL_FROM      – sender, e.g. "Acme <hello@yourdomain.com>" (domain must be verified in Resend)
 *   APP_URL         – link included in the email
 */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const { subject, text, html } = welcomeEmailContent(user);
  const apiKey = process.env.RESEND_API_KEY;

  if (!apiKey) {
    console.info(`[welcome-email] RESEND_API_KEY not set; would send to ${user.email}:\n${text}`);
    return;
  }

  const res = await fetch(RESEND_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
      // Prevents duplicate sends if this request is retried for the same user.
      "Idempotency-Key": `welcome-${user.id}`,
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM ?? "Acme <onboarding@resend.dev>",
      to: [user.email],
      subject,
      text,
      html,
    }),
  });

  if (!res.ok) {
    throw new Error(`Resend error ${res.status}: ${await res.text()}`);
  }
}
