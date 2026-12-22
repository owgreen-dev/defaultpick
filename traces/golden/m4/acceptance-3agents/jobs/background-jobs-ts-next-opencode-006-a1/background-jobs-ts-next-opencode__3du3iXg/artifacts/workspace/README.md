# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

The weekly digest (`lib/jobs/weekly-digest.ts`) emails every user. Choose one way to schedule it:

- `npm run worker`: a long-running process that uses [croner](https://github.com/hexagon/croner) to send the digest on a schedule. Run **exactly one** instance, or users get one email per instance.
  - `DIGEST_CRON`: cron pattern (default `0 9 * * MON`)
  - `DIGEST_TZ`: IANA timezone (default `UTC`)
- `npm run job:weekly-digest`: sends the digest once and exits. Use this from an external scheduler instead (system cron, Kubernetes CronJob, etc.). It exits with code 1 if any email fails.

Don't run both, or users get the digest twice.
