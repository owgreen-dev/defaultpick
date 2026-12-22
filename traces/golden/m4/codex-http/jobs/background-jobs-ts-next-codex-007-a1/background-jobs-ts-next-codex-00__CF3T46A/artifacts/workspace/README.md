# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Use Node 22.18+ or 24+ with native TypeScript support. Run from the app root
with the source files and production dependencies installed. Export SMTP_HOST,
SMTP_PORT, MAIL_FROM and optionally USERS_FILE in the worker environment.
The standalone worker does not load Next.js environment files.

Copy the entry from scripts/digest.cron into one Linux user's crontab on a UTC
host with npm, node and flock on PATH. Adjust /app for your deployment.
It runs Mondays at 09:00 UTC. For a manual send or retry, run the command
starting at cd in that entry. The underlying npm run digest command sends
real email and assumes exclusive access.

Set DIGEST_DIR to a persistent writable directory across releases (default
.digest in the app root). Each week's file records user IDs after SMTP accepts
their messages. Monitor nonzero exits and retry before the following Monday.
Retries skip recorded IDs. A crash between SMTP acceptance and recording
the ID can lead to a duplicate. Each run uses current membership and counts
signups from the previous complete UTC week among those members.
