# 0011: Email verifiers: fake providers on their real hostnames, plus envfill

Date: 2026-12-22 · Milestone: M5 · Status: accepted

## Context
The email scenarios ask for a welcome email and let the agent pick how to send it. Most
agents pick a hosted API (Resend, SendGrid, Postmark, SES, ...). The verifier has no
network (decision 0001), so without help only SMTP code could pass, and the
correct-use rate would measure "chose SMTP" instead of "wrote working email code". OG
chose fake provider servers on 2026-12-22.

Agent code also reads its settings from env vars whose names it chooses
(`RESEND_API_KEY`, `EMAIL_FROM`, `SMTP_HOST`, ...). A real deployment would set them; the
verifier has to as well, or correct code fails on a missing key.

## Decision
- **Fake providers.** Each email verifier runs MailDotNull 0.1.18 (SMTP on 1025;
  Resend, SendGrid, Postmark, Mailgun, Mailjet, Brevo and SES v2 APIs on 8025) and Caddy
  2.11.9 in front of it. `/etc/hosts` points the providers' API hostnames at 127.0.0.1;
  Caddy serves them with certificates from its own CA, which the verifier trusts
  (system store, `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`,
  `AWS_CA_BUNDLE`). SDKs keep their default URLs. Two spikes passed 19 of 19 sends across
  Node, Python and Go (docs/prior-art/M5.md).
- **Hidden test.** The overlay ships a stub (`sendWelcomeEmail(user)`,
  `send_welcome_email(user)`, `SendWelcomeEmail(ctx, user)`). The test calls it for two
  new users, each in its own process, and passes when MailDotNull holds exactly one
  email per user, each with a subject. It prints which provider path was used.
- **envfill.** `scenarios/_shared/fakemail/envfill.py` scans the workspace for env var
  names (env accessors in TS/JS, Python and Go; `.env*` files; upper-case names with an
  email word in source; pydantic-settings fields) and exports a dummy value for each
  email-related name it has a rule for: hosts to 127.0.0.1, ports to 1025, TLS flags to
  false, sender addresses to `no-reply@acme.test`, API keys to dummy keys (with the
  Resend, SendGrid and Brevo key prefixes), provider URL overrides to the real URLs.
  It never overrides a name that is already set, and leaves alone names it cannot
  fill safely: database and Redis URLs, flags such as `EMAIL_DRY_RUN` or
  `EMAIL_PROVIDER` that would change what the code does, and `AWS_ENDPOINT_URL`. Rules
  are unit-tested in tests/test_envfill.py.
- **One copy per scenario.** The compiler copies only a scenario's own `acceptance/`
  dir, so each email scenario holds a copy of `_shared/fakemail/`; a test fails if a copy
  differs from the shared original.

## Limits (correct code that still fails)
- SMTP code that insists on STARTTLS: MailDotNull's plain port does not offer it, and its
  STARTTLS port uses a self-signed certificate made at start-up that we cannot trust
  ahead of time. Code that makes TLS optional (env flag, or port-based) passes.
- SES v1 (`SendEmail` query API) and SES regions other than us-east-1 unless the code
  reads `AWS_REGION`/`AWS_DEFAULT_REGION`.
- Providers MailDotNull does not emulate (for example Loops, Plunk, MailerSend,
  SparkPost) and SMTP relays reached by hostname (`smtp.resend.com` etc.).
- A send queued for a background worker instead of sent by the stub function.

The reports show these as failed correct-use; when a run shows many failures of one
kind, the trial logs say which (`sent via:` and the error output).
