# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- `npm run worker` runs the background job process, which emails the weekly digest
  (`lib/jobs/weekly-digest.ts`) to every user. Defaults to Mondays 09:00 UTC; override with
  `DIGEST_CRON` and `DIGEST_TZ`. Run exactly one worker so users aren't emailed twice.
- `npm run digest:send` sends the digest once, right away
