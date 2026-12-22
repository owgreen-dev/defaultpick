# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Run one persistent instance of `npm run worker` alongside Next.js with
dev dependencies installed for tsx. Supply the same USERS_FILE, SMTP_HOST,
SMTP_PORT and MAIL_FROM environment variables as the app. The worker sends
individual emails on Mondays at 09:00 UTC. It logs failures after attempting
all recipients. It skips missed runs during downtime and does not retry.
