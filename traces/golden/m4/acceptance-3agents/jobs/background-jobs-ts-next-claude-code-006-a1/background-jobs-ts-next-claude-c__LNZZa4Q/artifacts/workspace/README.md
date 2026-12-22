# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs live in `lib/jobs/` and are registered by name in `lib/jobs/index.ts`.
Run one with:

```sh
npm run job -- weekly-digest
```

The runner (`scripts/run-job.ts`) runs a single job and exits: `0` on success,
`1` if the job failed, `2` for an unknown job name. It does **not** schedule
anything itself — trigger it from cron or your platform's scheduler, so each
job runs once per tick no matter how many app instances are up. Example crontab
(Mondays 09:00 server time):

```cron
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest >> /var/log/acme-jobs.log 2>&1
```

The runner uses `tsx`, which is currently a devDependency — make sure it's
installed wherever jobs run (or move it to `dependencies`).

### Jobs

- `weekly-digest` — emails every user a list of members who joined in the last
  7 days. Sends nothing if nobody joined. A failed recipient doesn't stop the
  others, but the job exits non-zero. Not idempotent: running it twice sends twice.

To add a job: write it in `lib/jobs/`, register it in `lib/jobs/index.ts`, and
add a schedule entry.
