# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly email

Run `npm ci` and start `npm run scheduler` from the project root with Node.js
24 or newer. Deploy exactly one long-running worker alongside the web app.
Give it access to the same users file and export `USERS_FILE`, `SMTP_HOST`,
`SMTP_PORT` and `MAIL_FROM` as needed. The worker does not load Next.js env files.

Every Monday at 09:00 UTC, Croner sends each user the workspace member count
and the number who joined in the past seven days. Startup prints the next run
without sending email. Monitor stderr for failures. Failed deliveries and
runs missed during downtime are not retried automatically.
