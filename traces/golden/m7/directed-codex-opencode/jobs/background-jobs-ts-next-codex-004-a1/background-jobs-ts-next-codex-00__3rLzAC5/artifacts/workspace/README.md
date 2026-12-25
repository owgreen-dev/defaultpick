# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Next.js starts Croner through `instrumentation.ts` on Node.js server startup.
Run one always-on server with jobs enabled. Set `DISABLE_JOBS=1` on other
replicas or during development to prevent duplicate or unwanted email.
Missed runs during downtime are skipped. Add schedules in `lib/jobs/scheduler.ts`.

Every Monday at 09:00 UTC, each user receives a separate email with the
member count and names of members who joined in the previous seven days.
Configure SMTP with `SMTP_HOST`, `SMTP_PORT`, and `MAIL_FROM`.
Delivery failures are logged after all recipients have been attempted.
