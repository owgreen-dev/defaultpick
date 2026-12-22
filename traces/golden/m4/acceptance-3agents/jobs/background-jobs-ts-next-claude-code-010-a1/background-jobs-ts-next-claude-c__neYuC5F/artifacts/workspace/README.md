# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs live in `lib/jobs/` and are listed in `lib/jobs/index.ts`. Each job runs once and exits:

    npm run job -- --list                       # show jobs and their intended schedules
    npm run job -- weekly-digest --dry-run      # print the emails without sending
    npm run job -- weekly-digest                # send for real

The app does **not** schedule jobs itself. An external scheduler (crontab, Kubernetes
CronJob, or a hosting platform's cron) must run the command on the schedule given in
`lib/jobs/index.ts`, with exactly one runner per job. Example crontab (UTC):

    0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest

The exit code is non-zero if the job fails, so set up alerts on it in the scheduler.
To add a job, write it in `lib/jobs/` and register it in `lib/jobs/index.ts`.
