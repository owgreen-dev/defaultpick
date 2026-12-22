#!/bin/bash
# Reference solution with Resend. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund resend@6.50.1
cat > lib/email/welcome.ts <<'TS'
import { Resend } from "resend";
import type { User } from "../db";

const resend = new Resend(process.env.RESEND_API_KEY);

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  const { error } = await resend.emails.send({
    from: process.env.EMAIL_FROM ?? "Acme <no-reply@acme.test>",
    to: user.email,
    subject: "Welcome to Acme",
    text: `Hi ${user.name},\n\nThanks for signing up for Acme.\n`,
  });
  if (error) throw new Error(`welcome email to ${user.email} failed: ${error.message}`);
}
TS
printf 'RESEND_API_KEY=\nEMAIL_FROM="Acme <no-reply@acme.test>"\n' > .env.example
