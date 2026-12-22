# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

On one always-on Linux host using UTC, merge the entries from
`scripts/crontab` into the app user's crontab with `crontab -e`.
Adjust /app to the checkout path. Install with `npm ci --include=dev`
for tsx. Provide Node and npm on cron's PATH, flock, write access for
the lock file, and the same USERS_FILE, SMTP_HOST, SMTP_PORT and MAIL_FROM
environment as the app. Cron does not load Next.js env files.
Monitor cron output and failures. Exit 75 indicates overlap.

The digest runs Mondays at 09:00 UTC. Run `npm run job:weekly-digest`
to send immediately to every user. It attempts all recipients and exits
nonzero on failures. Reruns can duplicate successful deliveries.
Run `npx tsx --test scripts/weekly-digest.test.ts` without SMTP.

For another job, add its function under lib/jobs, a one-shot script,
an npm command and a cron entry with a distinct lock. Update the installed
crontab when schedules change.
