# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

On one Linux host, merge `scripts/crontab` into the app user's crontab.
Adjust /app to the writable checkout path. Use Cronie with CRON_TZ support
or a UTC host. Ensure cron can find npm, node and flock, install dependencies
with `npm ci --include=dev` for tsx, and supply USERS_FILE, SMTP_HOST,
SMTP_PORT and MAIL_FROM in the cron environment as needed. The CLI does
not load Next.js environment files.

Every Monday at 09:00 UTC the digest sends each member the workspace size
and count of current members who joined in the previous seven days.
The lock prevents simultaneous runs on that host. Monitor cron output for
errors. A partial failure exits nonzero after attempting all deliveries.
Running `npm run job -- weekly-digest` manually sends to everyone again.

Register new async functions in `scripts/run-job.ts` and add a cron line
with its own lock file. Run `npm test` for offline digest tests.
