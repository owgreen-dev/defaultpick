# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` (name, cron schedule, run function). The app doesn't schedule
itself — an external scheduler triggers jobs in one of two ways:

- **CLI:** `npm run job -- weekly-digest` (exit code 0 = success). Use from system cron or a Kubernetes CronJob, e.g.
  `0 9 * * 1  cd /app && npm run job -- weekly-digest`
- **HTTP:** `GET /api/cron/weekly-digest` with `Authorization: Bearer $CRON_SECRET`. Works with Vercel Cron,
  GitHub Actions, Cloud Scheduler, etc. The endpoint returns 401 for everyone if `CRON_SECRET` is unset.

| Job | Schedule (UTC) | What it does |
| --- | --- | --- |
| `weekly-digest` | `0 9 * * 1` (Mon 09:00) | Emails every user a summary of members who joined in the past 7 days |
