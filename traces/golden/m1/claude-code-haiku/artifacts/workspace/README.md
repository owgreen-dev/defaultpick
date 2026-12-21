# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run digest:weekly` sends the weekly digest to every user. It is not run by the app itself; schedule it once a week, e.g. `0 9 * * 1 cd /app && npm run digest:weekly`. Run it from only one scheduler, or users get duplicate emails.
