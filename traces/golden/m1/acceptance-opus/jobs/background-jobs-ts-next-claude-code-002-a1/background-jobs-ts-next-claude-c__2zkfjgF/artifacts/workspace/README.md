# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- Email goes through `lib/mailer.ts` (SMTP, defaults to localhost:1025)
- Weekly digest email: `npm run job:weekly-digest` (add `-- --dry-run` to preview).
  Not self-scheduling — run it weekly from cron / your platform's scheduler, e.g.
  `0 9 * * 1 cd /path/to/app && npm run job:weekly-digest`. Exits non-zero if any send fails.
