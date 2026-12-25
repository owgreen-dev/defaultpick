# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Recurring jobs are in `lib/jobs/scheduler.ts` (croner). They start with the server through `instrumentation.ts`
  - Weekly digest: Mondays 09:00 in `JOBS_TIMEZONE` (default `UTC`)
  - Set `JOBS_ENABLED=false` to stop jobs running on an instance
  - Run a job now: `npm run job -- weekly-digest`
