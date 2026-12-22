# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Background jobs

- **Weekly digest** (`lib/jobs/weekly-digest.ts`): emails every user a list of teammates who joined in the last 7 days. One failed send doesn't stop the others; failures are logged.
- `npm run worker` starts the long-running scheduler (`scripts/worker.ts`, uses [croner](https://github.com/hexagon/croner)). Default schedule is Mondays 09:00 UTC; override with `WEEKLY_DIGEST_CRON` / `WEEKLY_DIGEST_TZ`. **Run exactly one worker instance**, or users get duplicate emails.
- `npm run job:weekly-digest` sends the digest once, right now. It exits non-zero if any send failed. Use it for manual runs, or from an external scheduler (system cron, k8s CronJob) instead of the worker.
