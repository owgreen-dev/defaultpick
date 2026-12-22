# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run worker` starts the background worker (weekly digest, Mondays 09:00 UTC by default; override with `DIGEST_CRON` / `DIGEST_TZ`). Run exactly one instance.
- `npm run digest:send-now` sends the weekly digest once and exits
