# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Run one persistent instance of `npm run worker` alongside the web server.
Croner schedules delivery every Monday at 09:00 UTC. The worker reads the
current user list and sends each member a separate email with the total
membership and new joins over the previous seven days. Use the same
`USERS_FILE`, `SMTP_HOST`, `SMTP_PORT` and `MAIL_FROM` settings as the app.
Missed runs and failed deliveries are not retried automatically.
