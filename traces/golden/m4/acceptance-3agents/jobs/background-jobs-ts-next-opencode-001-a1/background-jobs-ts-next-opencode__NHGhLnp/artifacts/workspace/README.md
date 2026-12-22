# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs live in `lib/jobs/` and are registered in `lib/jobs/index.ts`. Each job runs once per invocation and exits
non-zero on failure. An external scheduler (system cron, Kubernetes CronJob, etc.) is responsible for timing.

- `npm run job -- --list` lists jobs and their intended schedule (UTC cron)
- `npm run job -- weekly-digest --dry-run` prints the emails without sending
- `npm run job -- weekly-digest` sends for real (needs `SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM` in production)

Example crontab entry (Mondays 09:00 UTC):

```
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest >> /var/log/acme-jobs.log 2>&1
```

To add a job: write a `(ctx: JobContext) => Promise<void>` function in `lib/jobs/`, register it in
`lib/jobs/index.ts`, and add a matching scheduler entry. Use `ctx.now` instead of `new Date()` and honor `ctx.dryRun`.
