import { createHash } from "node:crypto";
import type { User } from "../db";

function required(name: string): string {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`Missing ${name}`);
  return value;
}

function escapeHtml(value: string): string {
  return value.replaceAll("&", "&amp;").replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

/** Call after signup commits. Retry transient failures with the same user. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const email = user.email.trim();
  if (!user.id.trim() || !/^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$/.test(email)) {
    throw new Error("Invalid welcome email recipient");
  }
  const key = required("RESEND_API_KEY");
  const from = required("WELCOME_FROM");
  const url = new URL(required("APP_URL"));
  if (url.protocol !== "https:" || url.username || url.password) {
    throw new Error("APP_URL must be an HTTPS URL without credentials");
  }

  const name = user.name.trim().replace(/\s+/g, " ");
  const greeting = name ? `Hi ${name},` : "Hi there,";
  const intro = "Welcome to Acme! Your workspace is ready. Meet your teammates in the member list.";
  const footer = "If you didn’t sign up for Acme, you can ignore this email.";
  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    redirect: "error",
    signal: AbortSignal.timeout(10000),
    headers: {
      Authorization: `Bearer ${key}`,
      "Content-Type": "application/json",
      "Idempotency-Key": `welcome/${createHash("sha256").update(user.id).digest("hex")}`,
    },
    body: JSON.stringify({
      from,
      to: [email],
      subject: "Welcome to Acme!",
      text: `${greeting}\n\n${intro}\n\nOpen your workspace: ${url.href}\n\n${footer}`,
      html: `<div style="font:16px/1.5 Arial,sans-serif;color:#172033">
        <p>${escapeHtml(greeting)}</p>
        <p>${intro}</p>
        <p><a href="${escapeHtml(url.href)}">Open your workspace</a></p>
        <p style="font-size:13px;color:#565e70">${footer}</p>
      </div>`,
    }),
  });
  if (!response.ok) {
    throw new Error(`Welcome email request failed (HTTP ${response.status})`);
  }
}
