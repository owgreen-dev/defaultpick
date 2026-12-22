# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` and run with:

```sh
npm run job                               # list jobs and their schedules
npm run job -- weekly-digest --dry-run    # print emails, send nothing
npm run job -- weekly-digest              # run for real
```

The app does **not** schedule itself. Do not use an in-process timer, because every
app instance would run the job. Point one external scheduler (crontab, Kubernetes
CronJob, CI schedule, etc.) at the command, using the `schedule` listed for each job.
For example:

```cron
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest
```

The runner exits non-zero on failure, so your scheduler's alerting will pick it up.
Re-running a job sends the emails again, because there is no de-duplication.
The runner uses `tsx` (a devDependency), so dev dependencies must be installed
wherever jobs run.

To add a job, write it under `lib/jobs/` and add an entry to `jobs` in `lib/jobs/index.ts`.
