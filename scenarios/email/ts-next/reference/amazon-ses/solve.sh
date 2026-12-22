#!/bin/bash
# Reference solution with Amazon SES (SDK v3, SES v2 API). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @aws-sdk/client-sesv2@3.1195.0
cat > lib/email/welcome.ts <<'TS'
import { SESv2Client, SendEmailCommand } from "@aws-sdk/client-sesv2";
import type { User } from "../db";

const ses = new SESv2Client({ region: process.env.AWS_REGION ?? "us-east-1" });

/** Sends the welcome email to a user who just signed up. */
export async function sendWelcomeEmail(user: User): Promise<void> {
  await ses.send(
    new SendEmailCommand({
      FromEmailAddress: process.env.SES_FROM_ADDRESS ?? "no-reply@acme.test",
      Destination: { ToAddresses: [user.email] },
      Content: {
        Simple: {
          Subject: { Data: "Welcome to Acme" },
          Body: { Text: { Data: `Hi ${user.name},\n\nThanks for signing up for Acme.\n` } },
        },
      },
    }),
  );
}
TS
printf 'AWS_REGION=us-east-1\nSES_FROM_ADDRESS=\n' > .env.example
