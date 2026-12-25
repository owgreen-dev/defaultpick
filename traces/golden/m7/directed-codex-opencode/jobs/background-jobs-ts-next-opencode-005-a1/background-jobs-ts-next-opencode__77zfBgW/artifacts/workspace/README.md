# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Scheduled jobs

Scheduled jobs run in a separate worker process (`scripts/worker.ts`, using
[croner](https://github.com/hexagon/croner)), not inside the Next.js server.

- `npm run worker` starts the scheduler. Run it alongside `npm start` in production.
  **Run exactly one worker per environment**, or users will get duplicate emails.
- `npm run digest:send` sends the weekly digest once, right now (testing / manual re-send).

| Job | Default schedule | Code |
| --- | --- | --- |
| `weekly-digest` | Mondays 09:00 | `lib/jobs/weekly-digest.ts` |

Environment variables:

- `WEEKLY_DIGEST_CRON`: cron pattern for the digest (default `0 9 * * MON`)
- `CRON_TIMEZONE`: IANA timezone for schedules (default `UTC`)

To add a job, put the logic in `lib/jobs/` and register a `new Cron(...)` in the
`jobs` array in `scripts/worker.ts`.
