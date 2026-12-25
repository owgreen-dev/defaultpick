# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Scheduled jobs run in a separate worker process (`scripts/worker.ts`, using `croner`), not in the Next.js server.

- `npm run worker` starts the worker. **Run exactly one worker per environment.** Each worker schedules every job, so two workers would send each email twice.
- `npm run digest:send` sends the weekly digest once and exits. Use it for manual runs or testing.

Weekly digest (`lib/jobs/weekly-digest.ts`): Mondays 09:00 UTC by default. Override with `WEEKLY_DIGEST_CRON` (cron pattern) and `WEEKLY_DIGEST_TZ` (IANA timezone).
