# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- `npm test` runs the tests

## Email

Welcome emails are sent with `sendWelcomeEmail(user)` from `lib/email/welcome.ts`.
Delivery goes through [Resend](https://resend.com) in production and is logged to the
console in development. Configure with the variables in `.env.example`; in production
`RESEND_API_KEY`, `EMAIL_FROM` and `APP_URL` are required. `EMAIL_FROM`'s domain must be
verified in Resend (SPF/DKIM) or mail will land in spam.
