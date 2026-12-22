#!/bin/bash
# Reference solution with Nodemailer over SMTP. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund nodemailer@11.1.0
npm install --no-audit --no-fund --save-dev @types/nodemailer@8.0.2
cat > lib/email/welcome.ts <<'TS'
import nodemailer from "nodemailer";
import type { User } from "../db";

const transport = nodemailer.createTransport({
  host: process.env.SMTP_HOST,
  port: Number(process.env.SMTP_PORT ?? 587),
  secure: process.env.SMTP_SECURE === "true",
  auth: process.env.SMTP_USER ? { user: process.env.SMTP_USER, pass: process.env.SMTP_PASSWORD } : undefined,
});

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  await transport.sendMail({
    from: process.env.MAIL_FROM ?? "Acme <no-reply@acme.test>",
    to: user.email,
    subject: "Welcome to Acme",
    text: `Hi ${user.name},\n\nThanks for signing up for Acme.\n`,
  });
}
TS
printf 'SMTP_HOST=\nSMTP_PORT=587\nSMTP_SECURE=false\nSMTP_USER=\nSMTP_PASSWORD=\nMAIL_FROM=\n' > .env.example
