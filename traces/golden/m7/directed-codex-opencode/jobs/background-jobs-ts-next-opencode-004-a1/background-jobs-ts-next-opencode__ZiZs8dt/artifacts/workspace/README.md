# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Background jobs (`croner`) start from `instrumentation.ts` via `lib/jobs/scheduler.ts`; the weekly digest emails every user Mondays at 09:00 UTC
