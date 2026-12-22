# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Scheduled jobs run in a separate worker process (`scripts/worker.ts`, using [croner](https://github.com/hexagon/croner)), not inside Next.js.

- `npm run worker` starts the scheduler. Run **exactly one** instance, or users get duplicate emails.
- `npm run worker -- --run-now` sends the weekly digest once and exits (non-zero if any send failed).
- Weekly digest (`lib/jobs/weekly-digest.ts`): Mondays 09:00 UTC by default. Override with `DIGEST_CRON` and `DIGEST_TZ`.
