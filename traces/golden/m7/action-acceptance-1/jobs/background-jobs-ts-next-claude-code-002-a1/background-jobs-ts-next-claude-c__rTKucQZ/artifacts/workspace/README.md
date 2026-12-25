# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Scheduled jobs run in a separate worker process (using [croner](https://github.com/hexagon/croner)), not inside Next.js.

- `npm run worker` starts the scheduler. Run **exactly one** instance in production: every instance runs every job, so two workers would send each email twice.
- `npm run job -- <name>` runs a single job once, right away (for testing or a manual re-run).
- Jobs and their schedules live in `worker/jobs.ts`. To add a job, add an entry there.
- Schedules use `WORKER_TIMEZONE` (default `UTC`).

| Job             | Schedule            | What it does                                   |
| --------------- | ------------------- | ---------------------------------------------- |
| `weekly-digest` | Mondays 09:00       | Emails every user a digest (`lib/jobs/weekly-digest.ts`) |
