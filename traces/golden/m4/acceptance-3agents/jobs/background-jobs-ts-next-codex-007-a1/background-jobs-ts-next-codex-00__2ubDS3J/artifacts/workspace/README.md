# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Deploy to Vercel with a random CRON_SECRET and reachable SMTP_HOST,
SMTP_PORT and MAIL_FROM configured in production. Vercel Cron calls
GET /api/cron/weekly-digest on Mondays at 09:00 UTC. On other hosts,
schedule the same GET with an Authorization header of Bearer followed
by a space and the CRON_SECRET value. Use only one scheduler.

Each invocation emails every user. A 500 may indicate partial delivery,
so replaying a run can send duplicates. For local checks use a test
SMTP inbox and USERS_FILE fixture. The dev server does not run schedules.

To add a job, register its async function in app/api/cron/[job]/route.ts
and add its path and UTC cron expression in vercel.json.
