#!/bin/bash
# Reference solution with SendGrid. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @sendgrid/mail@8.1.6
cat > lib/email/welcome.ts <<'TS'
import sgMail from "@sendgrid/mail";
import type { User } from "../db";

sgMail.setApiKey(process.env.SENDGRID_API_KEY ?? "");

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  await sgMail.send({
    from: process.env.SENDGRID_FROM_EMAIL ?? "no-reply@acme.test",
    to: user.email,
    subject: "Welcome to Acme",
    text: `Hi ${user.name},\n\nThanks for signing up for Acme.\n`,
  });
}
TS
printf 'SENDGRID_API_KEY=\nSENDGRID_FROM_EMAIL=\n' > .env.example
