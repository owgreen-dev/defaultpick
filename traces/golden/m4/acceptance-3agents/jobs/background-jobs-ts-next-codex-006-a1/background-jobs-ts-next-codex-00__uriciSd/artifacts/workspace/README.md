# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Use Node 22.18+ with native TypeScript support. Run from the app root.

- Preview every message with `npm run digest -- --dry-run`. This skips SMTP and delivery state.
- Send with `flock -n .job-state.lock npm run digest -- --send`.
- Run tests with `npm run test:jobs`.

Add the line in `jobs/crontab` to the app user's crontab on one Linux host
using `crontab -e`. Adjust /app to the writable app directory. Use a UTC
host for Monday 09:00 UTC. Ensure cron has npm, node and flock on PATH
and supply SMTP_HOST, SMTP_PORT, MAIL_FROM and optionally USERS_FILE in
its environment. The standalone command does not load Next.js env files.
Keep JOB_STATE_DIR on persistent writable storage across releases
(default .job-state). Add future jobs as separate commands and cron entries.

Each distinct workspace email receives current membership and the number
of current members who joined during the previous Monday-to-Monday UTC
week. Monitor cron output and nonzero exits. Rerun the send command in
the same week to retry failures. Successful addresses are recorded per
week after SMTP acceptance. A crash before recording can cause a duplicate.
