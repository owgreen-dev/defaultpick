# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Scheduled jobs

`npm run scheduler` starts a long-running worker (`scripts/scheduler.ts`, using `croner`)
that runs background jobs. Run **exactly one** scheduler per environment, separate from
the web server. If you run more than one, jobs fire more than once (e.g. duplicate emails).

| Job | Default schedule | Override |
| --- | --- | --- |
| Weekly digest (`lib/jobs/weekly-digest.ts`) | Mondays 09:00 UTC | `DIGEST_CRON`, `DIGEST_TZ` |

To test a job quickly, run it every few seconds: `DIGEST_CRON="*/10 * * * * *" npm run scheduler`.
