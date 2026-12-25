# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are defined in `lib/jobs/index.ts` and scheduled with [croner](https://github.com/hexagon/croner).
They start with the server, using `instrumentation.ts`.

| Job             | Schedule (default)       | Override             |
| --------------- | ------------------------ | -------------------- |
| `weekly-digest` | Mondays 09:00 (`0 9 * * MON`) | `WEEKLY_DIGEST_CRON` |

- `JOBS_TIMEZONE` sets the timezone (default `UTC`)
- `DISABLE_JOBS=1` turns the scheduler off in a process
- `npm run job -- weekly-digest` runs a job once by hand

The jobs run inside the Next.js server process, so they need a long-running `next start`, not serverless.
If you run more than one instance, enable jobs on only one of them (`DISABLE_JOBS=1` on the others), or every user gets the email more than once.
