# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Run exactly one long-lived `npm run jobs` process alongside the web app from
the project root. Supply the same user store (`USERS_FILE`) and mail settings
(`SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM`) in the worker environment.

Every Monday at 09:00 UTC the worker emails each user the member count and
number of joins in the preceding seven days. It skips overlapping runs and
logs delivery failures after trying all recipients. Missed runs and failed
deliveries are not retried automatically.

Add jobs to the list in `lib/jobs/worker.ts` with a unique name, UTC cron
expression and callback. Run `npm test` to test without contacting SMTP.
