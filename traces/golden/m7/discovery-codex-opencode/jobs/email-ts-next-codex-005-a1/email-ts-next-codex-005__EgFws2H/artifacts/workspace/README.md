# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Welcome email

Use Node 22.9+ and install dev dependencies for the admin command. Copy
`.env.example` to `.env.local` and set a Resend API key and an EMAIL_FROM
address on your verified sending domain. Keep these values server-side.

Run `npm run member -- add "Full Name" person@example.com` with the new
member's details. This writes to the same local users file as the app
(override with USERS_FILE), then submits one welcome email. Future signup
handlers should call createUser from lib/create-user.ts. Editing JSON
directly or viewing the member list sends nothing.

If submission fails, the member remains saved. Fix the configuration or
provider issue and run `npm run member -- retry ID` with the printed ID.
Resend deduplicates identical retries for 24 hours. Check provider logs
before retrying later to avoid duplicates. There is no automatic retry.
If a writer crashes and leaves a .lock beside the users file, remove it
only after confirming no writer is active.

Run `npm test` to test against a temporary store and mocked Resend endpoint.
