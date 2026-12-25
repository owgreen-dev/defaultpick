# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

`npm run worker` runs the scheduler (`worker/digest-scheduler.ts`), which emails every user a digest
on a cron schedule via `croner`. Run it as its **own single-replica process** — not inside the
Next.js server, which may be scaled out or serverless.

| Env | Default | |
| --- | --- | --- |
| `DIGEST_CRON` | `0 9 * * MON` | cron pattern |
| `DIGEST_TIMEZONE` | `UTC` | IANA zone for the schedule and week boundaries |
| `DIGEST_CATCH_UP` | on | set `false` to skip sending a missed run at startup |
| `DIGEST_LEDGER_DIR` | `data/digest-ledger` | where per-user "sent this week" records live |

- Sends are idempotent per (ISO week, user), so retries, restarts and `npm run worker -- --run-now`
  never double-send. Failed users are released and picked up by the next run.
- Logs are one JSON line per event; alert on `level` = `warn`/`error`.
- The ledger must sit on persistent storage. Move it to a DB table with a unique
  `(week, user_id)` constraint when the app gets a real database.
