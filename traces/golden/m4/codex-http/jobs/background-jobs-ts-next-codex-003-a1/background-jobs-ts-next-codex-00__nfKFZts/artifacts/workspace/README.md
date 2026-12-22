# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Use Node 22.18+ with native TypeScript support. Configure SMTP_HOST, SMTP_PORT,
MAIL_FROM and optionally USERS_FILE in the job environment. Cron needs npm and
node on PATH and does not load Next.js environment files.

Add the line in deploy/weekly-digest.cron to one Linux service user's crontab
on a UTC host with flock installed. Adjust /app to the checkout path. Every
Monday at 09:00 UTC it sends each user the previous Monday–Sunday UTC signup
count and current membership total. Monitor cron stderr for failures.

For a manual send or retry from the project root run
`flock -n data/digest.lock npm run digest`. Keep data writable and persist
data/digest-state (or set DIGEST_STATE_DIR). Same-week retries skip recorded
successes. SMTP acceptance followed by a crash before recording can cause a
duplicate. Run npm test for an isolated test without SMTP.
