# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Add the line in `scripts/weekly-digest.cron` to one worker's user crontab
for Mondays at 09:00 in the host time zone. Adjust the app and npm paths
for your deployment. Ensure cron has Node on PATH, dev dependencies installed
(for tsx), and the same USERS_FILE, SMTP_HOST, SMTP_PORT and MAIL_FROM
environment as the app. Starting Next.js alone does not schedule email.

`npm run digest` immediately sends a separate email to every user.
Delivery failures are reported after all users have been attempted and
cause a nonzero exit. Rerunning sends to everyone again.

Run the isolated test with `npx tsx --test lib/jobs/weekly-digest.test.ts`.
