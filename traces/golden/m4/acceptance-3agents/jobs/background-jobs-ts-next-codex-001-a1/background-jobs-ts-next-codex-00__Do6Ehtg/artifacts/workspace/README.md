# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Run `npm run digest` from the checkout with Node 22.18+ or 24+.
This immediately emails every user. For a local smoke test, use a local
SMTP capture server and set `USERS_FILE` to a test JSON file.

For production, add the line in `scripts/weekly-digest.cron` to one
service account's crontab on a UTC Linux host with flock. Adjust /app
to the checkout path. Supply Node and npm on PATH and set SMTP_HOST,
SMTP_PORT, MAIL_FROM and optionally USERS_FILE in the job environment.
The job runs Mondays at 09:00 UTC independently of Next.js.

Monitor stderr and the exit status. Delivery errors include user IDs and
fail the job after all recipients have been attempted. The lock prevents
overlap on that host. A later rerun sends to everyone again, so avoid
automatic retries.
