# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email is sent with `sendEmail` (`lib/email/send.ts`) through [Resend](https://resend.com).
  Set `RESEND_API_KEY` and `EMAIL_FROM` (e.g. `Acme <hello@acme.com>`, from a verified domain).
  Without a key, emails are logged to the console in development and throw in production.
