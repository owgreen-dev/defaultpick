# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Recurring jobs are registered in `lib/jobs/index.ts`
  - `npm run jobs` starts the scheduler (long-running; run **exactly one** instance or jobs run twice)
  - `npm run job -- <name>` runs one job now; `npm run job -- --list` shows next run times
  - `weekly-digest` emails every user on Mondays 09:00 UTC
