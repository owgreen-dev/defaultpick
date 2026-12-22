# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

- `npm run worker` starts the job scheduler (`scripts/worker.ts`, using [croner](https://github.com/hexagon/croner)).
  Run it as a separate long-lived process alongside the web app, and run **exactly one** instance per
  environment; more will send duplicate emails.
- **Weekly digest** (`lib/jobs/weekly-digest.ts`) emails every user. By default it runs Mondays at 09:00 UTC.
  Change this with `DIGEST_CRON` (cron pattern) and `DIGEST_TZ` (IANA timezone).
- `npm run digest:send` sends the digest once and exits. Use it for manual sends or testing, or to trigger the job
  from an external scheduler such as system cron instead of running the worker.
