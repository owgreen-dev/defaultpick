# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Recurring jobs run inside the Next.js server process using [croner](https://github.com/hexagon/croner).
They are started from `instrumentation.ts` and defined in `lib/jobs/scheduler.ts`.

| Job | Default schedule | Code |
| --- | --- | --- |
| `weekly-digest` | Mondays 09:00 | `lib/jobs/weekly-digest.ts` |

Environment variables:

- `WEEKLY_DIGEST_CRON`: overrides the digest schedule (croner syntax, e.g. `0 9 * * MON`)
- `SCHEDULER_TZ`: timezone for all schedules (default `UTC`)
- `DISABLE_SCHEDULER=true`: don't start jobs in this process

`npm run digest:send` sends the digest once, right away.

Note: each server process runs its own scheduler. If you run more than one instance,
set `DISABLE_SCHEDULER=true` on all but one, or users will get duplicate emails.
