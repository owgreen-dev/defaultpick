# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Signup and welcome mail

Verify a sending domain in Resend and create a sending-only API key.
Set these server secrets in production or in an ignored .env.local for development.

```
RESEND_API_KEY=re_replace_me
WELCOME_FROM=Acme <hello@your-verified-domain.com>
SIGNUP_TOKEN=replace_with_a_random_secret
```

Run `npm run dev`. Call the endpoint from a trusted server only. Keep the
token out of browser code. With SIGNUP_TOKEN exported in your shell, run
the following using an inbox you control. This creates a member and sends real mail.

```sh
curl -i http://localhost:3000/api/signup \
  -H "Authorization: Bearer $SIGNUP_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Sam","email":"sam@example.com"}'
```

The homepage lists member emails. Restrict access before adding real users.
A 201 means the member was saved. Email failures are logged by user ID
and have no automatic retry. Duplicate addresses return 409 and skip email.
Retry a 503 after the current write finishes. Use persistent writable local
storage. If a crash leaves a users.json.lock file, remove it only after
confirming no writer is active.

Run `npx tsx --test tests/signup.test.ts` for an isolated test with mocked mail.
