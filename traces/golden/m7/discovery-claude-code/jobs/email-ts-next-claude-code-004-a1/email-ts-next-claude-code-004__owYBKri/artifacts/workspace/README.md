# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Transactional email

Email goes through `sendEmail()` in `lib/email/transport.ts`; templates live next to it
(e.g. `lib/email/welcome.ts`). Copy `.env.example` to `.env` and configure:

- `EMAIL_PROVIDER` — `console` (prints instead of sending; default outside production) or `resend`.
  Must be set explicitly in production.
- `EMAIL_FROM` — sender address (must be a verified domain with your provider).
- `RESEND_API_KEY` — required for `resend`.
- `APP_URL` — base URL used in links.

Preview/send the welcome email for a user: `npm run email:welcome -- u1`
