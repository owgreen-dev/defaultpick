# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts`, and each one has a suggested cron schedule (UTC). The app doesn't run a timer itself, so an external scheduler has to trigger each job. You can trigger a job either way:

- **HTTP:** `GET` or `POST /api/cron/<job>` with `Authorization: Bearer $CRON_SECRET`. Requests are rejected unless `CRON_SECRET` is set. This works with Vercel Cron (it sends that header automatically), GitHub Actions or any HTTP scheduler.
- **CLI:** `npm run job -- <job>`, for crontab or a Kubernetes CronJob. Run `npm run job` to list the jobs.

| Job | Schedule | What it does |
| --- | --- | --- |
| `weekly-digest` | `0 9 * * 1` (Mon 09:00 UTC) | Emails every user the member count and who joined in the last 7 days |

Example crontab entry:

```
0 9 * * 1  cd /srv/acme && npm run job -- weekly-digest
```
