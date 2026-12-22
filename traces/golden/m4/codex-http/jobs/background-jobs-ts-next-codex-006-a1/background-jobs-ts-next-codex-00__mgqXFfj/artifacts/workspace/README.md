# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Use Node 24+ with the source checkout and production dependencies installed.
Run `npm run job -- weekly-digest` from the project root to immediately email
every user their workspace member count and signups in the preceding seven days.
For local testing point USERS_FILE at a fixture and use a local SMTP capture server.
The runner reads process environment variables. Supply USERS_FILE, SMTP_HOST,
SMTP_PORT and MAIL_FROM directly to the scheduler. Next.js dotenv loading does
not run here.

On one UTC Linux host with cron and util-linux installed, use `crontab -e`
as the app account and merge the entries in scripts/crontab, adjusting PATH
and /app for the deployment. This schedules Mondays at 09:00 UTC independently
of the web processes. Ensure HOME is writable for the per-host overlap lock.
Monitor cron output and exit status. A delivery failure leaves the remaining
recipients running and produces a nonzero exit with failed IDs. Investigate
before retrying because a fresh invocation emails everyone again.

To add a job, export an async function in lib/jobs, register its name in
scripts/job.ts and add a schedule with its own lock file to scripts/crontab.
Update the deployed crontab too. Run `npm test` and `npm run typecheck` before deploying.
