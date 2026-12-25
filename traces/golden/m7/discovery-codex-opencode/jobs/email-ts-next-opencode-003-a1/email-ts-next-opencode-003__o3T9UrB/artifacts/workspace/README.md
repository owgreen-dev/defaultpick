# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Signup & welcome email

`POST /api/signup` with `{ "name": "...", "email": "..." }` creates a user and
sends a welcome email (`lib/email/welcome.ts`) after the response is returned.
Returns `201` with the user, `400` for invalid input, `409` if the email exists.

Email is sent through [Resend](https://resend.com) (`lib/email/send.ts`).
Copy `.env.example` to `.env.local` and set:

- `RESEND_API_KEY`: without it, emails are printed to the server log in dev,
  and sending fails with a logged error in production (signup still succeeds)
- `EMAIL_FROM`: sender address on a domain verified in Resend
- `APP_URL`: base URL for links in emails
