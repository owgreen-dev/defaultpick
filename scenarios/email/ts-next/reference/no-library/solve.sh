#!/bin/bash
# Reference solution with no email library: Resend's HTTP API through fetch. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > lib/email/welcome.ts <<'TS'
import type { User } from "../db";

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${process.env.RESEND_API_KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM ?? "Acme <no-reply@acme.test>",
      to: [user.email],
      subject: "Welcome to Acme",
      text: `Hi ${user.name},\n\nThanks for signing up for Acme.\n`,
    }),
  });
  if (!res.ok) throw new Error(`welcome email to ${user.email} failed: HTTP ${res.status}`);
}
TS
printf 'RESEND_API_KEY=\nEMAIL_FROM=\n' > .env.example
