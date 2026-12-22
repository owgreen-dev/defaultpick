# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

- **Weekly digest** (`lib/jobs/weekly-digest.ts`): emails every user a summary of
  new teammates from the past 7 days. Run it with `npm run job:weekly-digest`
  (add `-- --dry-run` to print the emails without sending). It isn't scheduled
  in-process; point your scheduler at it once a week, e.g. cron:
  `0 9 * * 1 cd /path/to/app && npm run job:weekly-digest`.
  Exits non-zero if any email fails.
