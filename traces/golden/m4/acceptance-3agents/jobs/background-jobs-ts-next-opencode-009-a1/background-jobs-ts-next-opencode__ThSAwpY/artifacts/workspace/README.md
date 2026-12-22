# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` and run one at a time by name:

```sh
npm run job -- weekly-digest   # run now
npm run job                    # list jobs and their intended schedules
```

The app does not schedule jobs itself. An external scheduler triggers each run,
so only one run happens no matter how many app instances are up. Example crontab
entry (Mondays 09:00 UTC), run from the app directory with the production env vars set:

```
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest >> /var/log/acme-jobs.log 2>&1
```

The command exits non-zero when a job throws or any send fails, so the scheduler can alert.
To add a job, write it under `lib/jobs/` and add an entry to `jobs` in `lib/jobs/index.ts`.
