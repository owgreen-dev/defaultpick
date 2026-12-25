# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Welcome emails

The app reads a JSON user list. Run a single scheduled job against that
list to welcome new user IDs. No email is sent during page renders.

1. Use Node 22.9+ and run `npm ci --include=dev` (the job uses tsx).
2. Set `RESEND_API_KEY` and `EMAIL_FROM` in the job environment or copy
   `.env.example` to `.env.local` and fill in a Resend sending key and an
   address on a verified domain.
3. Run `npm run welcome` from the project root before adding new users.
   The first run records all existing IDs without sending email.
4. Schedule the same command every few minutes, avoiding overlapping runs.
   Monitor nonzero exits. Failed sends are retried on the next run.

Keep `data/welcome.jsonl` on persistent writable storage alongside the user
list. Override the paths with `WELCOME_FILE` and `USERS_FILE` respectively.
A missing history file starts a new baseline, which skips pending users.
Use stable unique IDs. Resend's 24-hour idempotency window helps prevent
duplicates if a job stops between provider acceptance and recording an ID.
Acceptance does not guarantee inbox delivery.

Use `sendEmail` in `lib/email/send.ts` for other server-side plain text
messages. Run `npm test` for the welcome workflow with mocked delivery.
