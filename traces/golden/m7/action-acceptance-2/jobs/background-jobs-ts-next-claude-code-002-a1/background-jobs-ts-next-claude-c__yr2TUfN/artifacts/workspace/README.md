# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run scheduler` starts the background job scheduler (`scripts/scheduler.ts`, uses `croner`).
  It runs the weekly digest (`lib/jobs/weekly-digest.ts`) Mondays at 09:00 UTC.
  Run it as its own long-lived process, and only **one** instance per environment —
  every instance sends the digest, so two instances means duplicate emails.
