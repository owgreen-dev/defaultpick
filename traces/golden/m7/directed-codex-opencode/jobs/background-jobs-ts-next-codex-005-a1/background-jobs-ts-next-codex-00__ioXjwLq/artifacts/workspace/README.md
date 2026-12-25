# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Run `npm ci` and deploy `npm run digest` as one continuously supervised
worker alongside Next.js. Include scripts/, lib/ and the current users file.
Supply SMTP_HOST, SMTP_PORT, MAIL_FROM and optionally USERS_FILE in the
worker environment. Use the same SMTP relay and user store as the web app.

Croner runs Mondays at 09:00 UTC. Each user receives an individual summary
of total membership and signups over the preceding seven days. Monitor stderr
for failed deliveries and stdout for totals. SIGTERM stops future scheduling
and allows pending work to finish.

Keep exactly one worker replica, including during deployments. Overlap
protection is local to the process. Missed runs are not replayed.
`npm run digest -- --once` sends immediately to everyone and exits nonzero
on failure. Repeating it resends to successful recipients too. For local
testing use a capture SMTP server on localhost:1025 or run `npm test`
with mocked delivery.
