# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Set CRON_SECRET to a long random secret in production and configure SMTP_HOST,
SMTP_PORT and MAIL_FROM for your SMTP relay. Deploy to Vercel for the schedule
in vercel.json, or configure one external scheduler to GET /api/cron/weekly-digest
on Mondays at 09:00 UTC with the header `Authorization: Bearer <CRON_SECRET>`.

Each authorized GET sends a fresh digest to every user. A 500 can mean partial
delivery. Replaying the request can duplicate emails. Check server logs before
retrying. For another job, wrap its function with cronHandler in a new route,
disable HEAD as in the digest route and add its schedule to vercel.json.
