# Acme

Team workspace app built with Next.js.

- `npm run dev` starts the app on http://localhost:3000
- `npm run typecheck` checks types
- Users live in `data/users.json` (`lib/db.ts`)
- New users sign up at `/signup` and get a welcome email (`lib/email/welcome.ts`), sent via [Resend](https://resend.com)

## Email configuration

| Variable         | Description                                                                  |
| ---------------- | ---------------------------------------------------------------------------- |
| `RESEND_API_KEY` | Resend API key. If unset, emails are logged to the console instead of sent. |
| `EMAIL_FROM`     | Sender, e.g. `Acme <hello@yourdomain.com>` (domain must be verified in Resend). Defaults to Resend's test sender. |
| `APP_URL`        | Link used in the email. Defaults to `http://localhost:3000`.                 |
