# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest worker

`lib/jobs/weekly-digest.ts` emails every user a weekly digest. `scripts/weekly-digest-worker.ts`
schedules it with `croner`. It runs as a separate process from the web app.

- `npm run worker:digest` starts the scheduler (default: Mondays 09:00 UTC)
- `npm run worker:digest -- --once` sends the digest now and exits (non-zero exit if any send failed)
- `DIGEST_CRON` / `DIGEST_TIMEZONE` override the schedule, e.g. `DIGEST_CRON="0 8 * * 1" DIGEST_TIMEZONE="Europe/Berlin"`
- In production, start it with `node_modules/.bin/tsx scripts/weekly-digest-worker.ts` (not through `npm`/`npx`) so SIGTERM reaches the worker.
- Run **exactly one** worker instance. Each instance sends its own copy of the digest.
- On SIGTERM/SIGINT the worker stops scheduling and waits for an in-progress run to finish before exiting.
- Missed ticks (worker down at 09:00 Monday) are not replayed. Use `--once` to send manually.
