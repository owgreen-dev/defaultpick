# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs are registered in `lib/jobs/index.ts` with a cron schedule (UTC). The app doesn't run timers itself; an external scheduler triggers each job:

- HTTP: `GET /api/cron/<job>` with `Authorization: Bearer $CRON_SECRET` (returns 401 if `CRON_SECRET` is unset)
- CLI: `npm run job -- <job>`

| Job             | Schedule      | What it does                                 |
| --------------- | ------------- | -------------------------------------------- |
| `weekly-digest` | `0 9 * * 1`   | Emails every user member count + new members |
