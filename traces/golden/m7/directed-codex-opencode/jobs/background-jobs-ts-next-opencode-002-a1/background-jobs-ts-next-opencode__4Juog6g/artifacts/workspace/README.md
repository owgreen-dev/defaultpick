# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Recurring jobs are listed in `lib/jobs/index.ts` and scheduled with [croner](https://croner.56k.guru) by a separate worker process:

- `npm run worker` starts the scheduler. Run exactly **one** worker alongside the app, or jobs will run more than once.
- `npm run job -- weekly-digest` runs a single job right away and exits.
- `JOBS_TIMEZONE` (e.g. `Europe/Berlin`) sets the time zone for schedules. It defaults to the server's local time.

Current jobs:

- `weekly-digest`: emails every user a summary of the workspace, Mondays at 09:00.
