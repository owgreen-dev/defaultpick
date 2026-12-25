# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Weekly digest

A weekly digest email goes to every user. It's scheduled with
[croner](https://github.com/hexagon/croner) and runs in a separate worker
process, not inside the Next.js server. If the web app runs as several
replicas, an in-app scheduler would send duplicates.

- `npm run worker` starts the schedule. Run **exactly one** instance (e.g. its own container/service).
- `npm run digest:send` sends this week's digest now, then exits. It exits non-zero if any user failed. Use it for manual retries.

Config (env):

| Var | Default | Meaning |
| --- | --- | --- |
| `DIGEST_CRON` | `0 9 * * 1` | Cron pattern (Mondays 09:00) |
| `DIGEST_TZ` | `UTC` | IANA timezone for the schedule and week boundaries |
| `DIGEST_LEDGER_FILE` | `data/digest-ledger.json` | Record of who received which week's digest |

Behaviour:

- Each user gets at most one digest per ISO week. Every successful send is
  recorded in the ledger, so re-runs and restarts only email the users who were missed.
- Each send is retried 3 times with backoff. One user's failure doesn't stop
  the others. Failures are logged as JSON and fail `digest:send`.
- Overlapping ticks are skipped (`protect`). On SIGTERM the worker stops
  scheduling and waits up to 25s for an in-flight run to finish.
- The ledger is a local file, so the worker needs persistent disk. If you move
  users to a real database, move the ledger into the same database.
