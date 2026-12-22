# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)

## Recurring jobs

Jobs live in `lib/jobs/` and are registered in `lib/jobs/index.ts`. Each run is a
one-shot process started by an external scheduler — the web app itself does not
schedule anything, so running multiple app instances never double-sends.

- Run a job manually: `npm run job -- weekly-digest`
- Exit code is non-zero on failure, so the scheduler can alert on it.

| Job             | Schedule (UTC)      | What it does                                   |
| --------------- | ------------------- | ---------------------------------------------- |
| `weekly-digest` | Mondays 09:00 (`0 9 * * 1`) | Emails every user a list of members who joined in the past 7 days |

Example crontab entry (run on exactly **one** host, with the same env vars as the app —
`SMTP_HOST`, `SMTP_PORT`, `MAIL_FROM`, `USERS_FILE`):

```
0 9 * * 1  cd /path/to/app && npm run job -- weekly-digest >> /var/log/acme-jobs.log 2>&1
```

To add a job: create `lib/jobs/<name>.ts`, register it in `lib/jobs/index.ts`,
add a row above, and add the schedule entry to your scheduler.
