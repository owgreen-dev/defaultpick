# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Welcome email

Set server environment variables `RESEND_API_KEY`, `WELCOME_FROM` (a sender on a verified Resend domain), and `APP_URL` (the public HTTPS workspace URL). Keep the API key in your secret store.

This app currently only reads users. When adding signup, enqueue a welcome job as part of saving a new account. In the server worker, call `await sendWelcomeEmail(user)` from `lib/email/welcome.ts` with the newly created user. Never trigger delivery from page rendering or by scanning the member list.

Success means Resend accepted the request. Retry network errors, timeouts, HTTP 429 and 5xx with bounded backoff using the same user snapshot. Resend deduplicates identical requests per user ID for 24 hours. Track completion durably to prevent later repeats.

Run `npx tsx --test lib/email/welcome.test.ts` for mocked delivery tests.
