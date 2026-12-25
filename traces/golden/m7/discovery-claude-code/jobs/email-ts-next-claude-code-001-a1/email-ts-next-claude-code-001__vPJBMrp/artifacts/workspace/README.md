# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Email

`sendEmail` (`lib/email/send.ts`) picks a transport from `EMAIL_TRANSPORT`:

- `console` (default outside production) — logs emails instead of sending them
- `resend` — sends via [Resend](https://resend.com); needs `RESEND_API_KEY` and `EMAIL_FROM` (e.g. `Acme <hello@yourdomain.com>`)

In production, `EMAIL_TRANSPORT` must be set. `APP_URL` sets the link in the welcome email (`lib/email/welcome.ts`).
