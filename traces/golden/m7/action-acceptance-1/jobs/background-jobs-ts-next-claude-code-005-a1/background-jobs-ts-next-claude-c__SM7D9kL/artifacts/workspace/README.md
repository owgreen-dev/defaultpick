# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Weekly digest email (`lib/jobs/weekly-digest.ts`) is scheduled with `croner` from `instrumentation.ts` when the server starts: Mondays 09:00 UTC by default. Override with `DIGEST_CRON` / `DIGEST_TZ`, or set `DISABLE_CRON=1` to turn it off
