# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Run from the project root after `npm ci`. Jobs run independently of Next.js.

- Preview with `npm run job -- weekly-digest --dry-run`. This reads users and prints the summary without sending or recording deliveries.
- Send with `npm run job -- weekly-digest`. Each user receives an individual email with the current member count and the number of current users who joined during the previous Monday through Sunday in UTC.

To activate Monday 09:00 UTC delivery, merge the entry in [scripts/crontab](scripts/crontab)
into the service user's crontab on one UTC host. Adjust /app and ensure Node and npm
are on cron's PATH. Alternatively schedule the same command with a managed scheduler.
Supply USERS_FILE, SMTP_HOST, SMTP_PORT, MAIL_FROM and a writable persistent
JOB_STATE_DIR in the job environment. The CLI does not load Next.js .env files.
Keep the same state directory across deployments and runs. The local default is .job-state.

Monitor stderr and nonzero exits. Rerun during the same UTC week to retry failures.
Each run claims weekly-digest/<week-start>/<URL-encoded-user-id>.claim before sending
using exclusive file creation. Successful claims remain and SMTP errors release claims.
After a crash, check SMTP logs before removing any unsent claims and rerunning.
SMTP timeouts can also leave delivery uncertain and a retry may duplicate mail.
Old week directories can be archived after the retry window.

For another job, add a handler under lib/jobs, register it in scripts/job.ts,
implement dry-run and retry behavior, and add its schedule to scripts/crontab.
Run `npm test` for the job tests.
