# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs live in `lib/jobs/` and are registered by name in `lib/jobs/index.ts`.
Each run is a one-shot process started by an external scheduler — the web
server does not schedule anything itself, so running multiple app instances
never sends duplicate emails.

Run a job manually:

```sh
npm run job -- weekly-digest
```

The command exits non-zero on failure, so the scheduler can alert on it.

| Job             | Schedule (cron, UTC)       | What it does                                 |
| --------------- | -------------------------- | -------------------------------------------- |
| `weekly-digest` | `0 9 * * 1` (Mon 09:00)    | Emails every user a summary of new members   |

Example crontab entry on a host with the app checked out and dependencies installed:

```cron
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest >> /var/log/acme-jobs.log 2>&1
```

The job runner uses `tsx`, so install dev dependencies wherever jobs run.
Jobs read the same env vars as the app (`SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM`, `USERS_FILE`).
To add a job: create it in `lib/jobs/`, add it to the registry, and add its schedule to the table above and to your scheduler.
