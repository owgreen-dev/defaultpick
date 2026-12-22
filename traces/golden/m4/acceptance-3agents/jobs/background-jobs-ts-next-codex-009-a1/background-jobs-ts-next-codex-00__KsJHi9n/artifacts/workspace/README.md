# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Run `npm run digest:weekly` from the project root to send each user their
workspace membership total and signup count for the preceding seven days.
The command sends immediately. Set SMTP_HOST, SMTP_PORT and MAIL_FROM in
the job environment and optionally set USERS_FILE. The CLI does not load
Next.js environment files.

Install this crontab entry on one Linux host with the app dependencies
installed, adjusting the project path and ensuring npm and node are on PATH.
It runs Mondays at 09:00 in the host timezone. The lock prevents overlap.

```cron
0 9 * * 1 cd /app && flock -n "$HOME/.acme-digest.lock" npm run digest:weekly
```

Monitor the exit status. Delivery errors are reported after all recipients
have been attempted. A rerun sends again to everyone, so use a USERS_FILE
containing only failed users for retries.

Run `node --import tsx --test lib/jobs/weekly-digest.test.ts` to test without SMTP.
