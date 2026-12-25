# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

Run `npm ci` and start **one** long-running `npm run worker` process alongside
the web app. Supply the same environment variables and access to the same
users file as the app. The worker reads `USERS_FILE`, `SMTP_HOST`, `SMTP_PORT`
and `MAIL_FROM` from the process environment. Use a local SMTP catcher for development.

Croner schedules the digest every Monday at 09:00 UTC. Startup logs the next
run. Each user gets a separate email with total membership and new members
over the last seven days. Delivery failures are logged by user ID and the
worker continues with remaining recipients. There are no automatic retries
or catch-up runs after downtime. Monitor worker logs for failures.

Register more async jobs in the jobs array in `worker.ts`. Overlap protection
applies per job within one process. Multiple replicas will send duplicate mail.
SIGINT and SIGTERM stop scheduling while active deliveries finish.
Run `npm test` to check digest behavior without contacting SMTP.
