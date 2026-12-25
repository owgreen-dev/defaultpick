# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)

## Email

Transactional email lives in `lib/email/`. `transport.ts` handles delivery, and each email (for example `welcome.ts`) builds its message and calls `sendEmail`.

- `npm run email:welcome -- <user id or email>` sends the welcome email to an existing user
- In development, emails go to the console by default. Nothing is sent.

| Variable          | Purpose                                                              |
| ----------------- | -------------------------------------------------------------------- |
| `EMAIL_TRANSPORT` | `console` or `resend`. Required in production.                       |
| `RESEND_API_KEY`  | Resend API key (when `EMAIL_TRANSPORT=resend`)                       |
| `EMAIL_FROM`      | Sender, e.g. `Acme <hello@acme.com>`. Must be a domain verified in Resend. |
| `APP_URL`         | Public app URL used in email links. Required in production.          |

To add an email: create `lib/email/<name>.ts` with a `render…` function that returns an `EmailMessage`, plus a `send…` wrapper. Use `welcome.ts` as the model. Escape user-provided values in HTML.
