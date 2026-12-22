# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

Install the entry in `weekly-digest.crontab` in one worker user's crontab.
It runs every Monday at 09:00 in the host's time zone. Adjust /app to
the checkout path and make Node, npm, and the project's tsx dev dependency
available to the worker. Set SMTP_HOST, SMTP_PORT, MAIL_FROM and USERS_FILE
in the worker environment as needed.

`npm run digest:weekly` sends immediately to all users. Each message includes
the current member count and joins over the previous seven days. If any
deliveries fail, the job finishes the list and exits nonzero. Rerunning
sends to everyone again.
