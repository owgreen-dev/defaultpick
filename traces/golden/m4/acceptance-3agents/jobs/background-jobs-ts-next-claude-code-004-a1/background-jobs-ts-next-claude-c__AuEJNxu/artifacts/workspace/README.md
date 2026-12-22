# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run digest` starts the weekly digest worker (`scripts/digest-worker.ts`, schedule via `DIGEST_CRON`/`DIGEST_TZ`, default Mondays 09:00 UTC). Run only one instance.
- `npm run digest:now` sends the digest once and exits
