# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Recurring jobs are registered in `lib/jobs/index.ts` (cron schedules, UTC):
  - `npm run jobs` runs the scheduler worker (run it as a separate long-lived process next to the web app)
  - `npm run jobs -- run <name>` runs one job immediately; `npm run jobs -- list` lists them
