# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are listed in `lib/jobs/index.ts` (name, cron schedule, timezone, function) and scheduled with [croner](https://github.com/hexagon/croner).

- `npm run worker` starts the long-running worker that runs every job on its schedule. It's a separate process from the Next.js app. **Run exactly one worker per environment.** More than one would send duplicate emails.
- `npm run job -- <name>` runs one job once, right away (e.g. `npm run job -- weekly-digest`). Exits non-zero on failure.

If a job is still running when its next run comes around, that run is skipped. Errors are logged and don't stop the worker. On SIGTERM/SIGINT the worker waits up to 60s for running jobs to finish before exiting.

To add a job, write a function in `lib/jobs/` and add an entry to the `jobs` array.

| Job | Schedule | What it does |
| --- | --- | --- |
| `weekly-digest` | Mondays 09:00 UTC | Emails every user a list of members who joined in the past 7 days |
