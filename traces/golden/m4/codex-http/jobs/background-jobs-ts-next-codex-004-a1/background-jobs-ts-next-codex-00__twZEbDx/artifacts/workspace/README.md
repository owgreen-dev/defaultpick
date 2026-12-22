# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Add the contents of `scripts/weekly-digest.cron` to one worker account's
crontab to send every Monday at 09:00 UTC. Adjust /app to the checkout path.
Use cron with CRON_TZ support or a UTC host, and ensure flock, Node, npm
and the project's dev dependency tsx are available. Configure SMTP_HOST,
SMTP_PORT, MAIL_FROM and optionally USERS_FILE in the worker environment.

`npm run digest:weekly` sends immediately. Each member receives the current
member count and the number who joined in the preceding seven days.
The job attempts all recipients and exits unsuccessfully on any delivery
failure. The lock prevents overlapping scheduled runs on that host.
Rerunning sends to everyone again, including previous successes.
