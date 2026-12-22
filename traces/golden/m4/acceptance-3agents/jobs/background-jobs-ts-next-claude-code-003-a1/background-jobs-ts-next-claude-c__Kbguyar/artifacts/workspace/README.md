# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

- **Weekly digest** (`lib/jobs/weekly-digest.ts`): emails every user a summary
  of the workspace (member count, members who joined in the last 7 days).
  Run it with `npm run job:weekly-digest`. It is not scheduled in-process —
  trigger it once a week from your scheduler, e.g. crontab
  `0 9 * * 1 cd /path/to/app && npm run job:weekly-digest` (Mondays 09:00).
  Uses the same `SMTP_HOST` / `SMTP_PORT` / `MAIL_FROM` env vars as the app.
  Exits non-zero if any send failed; failed recipients are logged.
