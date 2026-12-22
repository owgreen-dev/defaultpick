# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Use Node 22.18+ (22.x) or Node 24+ with native TypeScript support.
Run jobs as standalone commands from the project root. Add each new
command to package.json and its schedule to jobs/crontab.

On one UTC host, merge jobs/crontab into the app user's crontab with
`crontab -e`, adjusting /app and PATH for the deployment. Provide
SMTP_HOST, SMTP_PORT, MAIL_FROM, USERS_FILE and JOB_STATE_DIR through
the scheduler environment as needed. Next.js does not load .env files
for these commands. Keep JOB_STATE_DIR (default .job-state) writable
and persistent across releases. Monitor cron output and exit status.

Every Monday at 09:00 UTC the digest emails every current user individually
with the previous Monday–Sunday join count and current membership total.
`npm run digest` sends immediately. Retry failures before the next UTC
Monday using the same command and state directory. Successful deliveries
are skipped. A crash during SMTP can leave an uncertain delivery marked
as sent. Check relay logs before clearing its receipt under
weekly-digest/<week-start>/<SHA-256 of user ID>. Expired weeks can be removed.

`npm test` uses fake delivery and temporary state.
