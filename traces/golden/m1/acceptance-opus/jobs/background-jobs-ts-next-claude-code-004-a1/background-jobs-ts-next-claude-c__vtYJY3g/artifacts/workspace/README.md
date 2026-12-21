# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run worker` runs background jobs (weekly digest email, Mondays 09:00 UTC by default; configure with `DIGEST_CRON` / `DIGEST_TZ`). Run exactly one worker instance. `npm run worker -- --once` sends the digest immediately.
