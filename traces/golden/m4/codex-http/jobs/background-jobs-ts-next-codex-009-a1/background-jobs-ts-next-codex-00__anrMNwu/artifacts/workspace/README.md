# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Run exactly one supervised copy of `npm run jobs` alongside Next.js from
the project root. Give it the same users file and export USERS_FILE,
SMTP_HOST, SMTP_PORT and MAIL_FROM as needed. The worker reads process
environment variables directly.

Every Monday at 09:00 UTC the worker emails each user the workspace member
count and the number who joined in the preceding seven days. It logs failures
after attempting all recipients. Missed runs and failed deliveries are not
retried. Running `npm run digest` sends immediately to everyone, including
anyone who already received this week's email.

Register more jobs in lib/jobs/worker.ts with a function returning the next
future date within 24 days (the Node timer limit) and an async task.
Run `npm test` to check scheduling and delivery without SMTP.
