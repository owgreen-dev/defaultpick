# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` (name, cron schedule in UTC, handler).

- Run one by hand: `npm run job weekly-digest` (`npm run job` lists them all)
- Trigger over HTTP: `GET /api/cron/<name>` with `Authorization: Bearer $CRON_SECRET`

The app does not run a scheduler itself. Point an external one at the endpoint or the CLI, for example:

```
# crontab: Mondays 09:00 UTC
0 9 * * 1  curl -fsS -H "Authorization: Bearer $CRON_SECRET" https://<host>/api/cron/weekly-digest
```
