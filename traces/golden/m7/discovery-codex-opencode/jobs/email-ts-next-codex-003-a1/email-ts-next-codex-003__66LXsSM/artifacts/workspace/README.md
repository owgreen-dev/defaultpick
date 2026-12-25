# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Welcome email

Set these server environment variables in .env.local for development or in your deployment settings, then restart the server.

- `RESEND_API_KEY` — a Resend API key with sending permission
- `WELCOME_FROM` — a sender on your verified Resend domain, such as `Acme <hello@example.com>`

Use one server process with persistent writable storage for the JSON member file.
Signup attempts delivery after saving each new member. Failures are logged and
do not undo signup. There is no automatic retry.
