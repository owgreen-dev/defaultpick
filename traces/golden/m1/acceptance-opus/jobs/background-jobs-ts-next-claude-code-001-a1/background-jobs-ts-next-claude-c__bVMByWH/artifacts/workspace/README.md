# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` with a name, a cron schedule (UTC), and a `run` function.

| Job | Schedule | What it does |
| --- | --- | --- |
| `weekly-digest` | `0 9 * * 1` (Mon 09:00 UTC) | Emails every user the week's new members and the member count |

The app doesn't run a scheduler itself; an external scheduler triggers jobs in one of two ways:

- **CLI:** `npm run job -- weekly-digest` (with no name it lists jobs). Exits non-zero on failure. Crontab example:
  `0 9 * * 1 cd /path/to/app && npm run job -- weekly-digest`
- **HTTP:** `GET` or `POST /api/cron/<job>` with `Authorization: Bearer $CRON_SECRET`. Returns 401 when the secret is missing or `CRON_SECRET` isn't set, 404 for an unknown job, and 500 when the job fails. Works with Vercel Cron, GitHub Actions, Cloud Scheduler, and similar schedulers.

To add a job, write the function under `lib/jobs/` and add an entry to `jobs` in `lib/jobs/index.ts`.
