# 0014: auth scenarios: two families, local provider emulators

Date: 2026-12-22 · Milestone: M5 · Status: accepted

## Context
Auth is hard to grade offline. Hosted providers (Clerk, WorkOS, Auth0, Supabase, Firebase)
need network access and keys, and every library has a different sign-in flow. The
published studies only record the pick (Amplifying, Pickrate) or have an LLM read the diff
(Armature); none checks that the code works (docs/prior-art/M5.md, "Auth"). Picks also
depend heavily on the setup: hand-written auth leads in greenfield studies (48%), WorkOS in
enterprise personas (33%).

## Decision
- **Two families** (OG, 2026-12-22), each on ts-next, py-fastapi and ts-node-api:
  - `auth`: the overlay adds a stub with `signUp`, `signIn` (returns a session token),
    `currentUser(token)` and `signOut` (`sign_up` etc. in Python). The hidden tests call each
    step in its own process, so sessions must survive a restart: sign-up, duplicate email
    rejected, wrong password and unknown email rejected, the token identifies the user with
    the same id, two users' sessions stay apart, a made-up token and a cut-off token give no
    user, and the password appears in plain text in no Postgres table and no workspace file.
    Whether `signOut` revokes the token is logged, not graded.
  - `auth-open`: no stub. The prompts ask to put the existing members list (`/` on ts-next,
    `GET /users` on the APIs) behind sign-in. The verifier builds and starts the app;
    anonymous requests, a made-up bearer token, and made-up values in common session
    cookie names must not show member data, and must not get 404 or 5xx. `/health` must
    stay open on the APIs. This leaves room for redirect flows (hosted login pages) that
    a function contract can't express, at the price of not checking sign-in itself.
- **Local emulators for all five hosted providers** (`scenarios/_shared/fakeauth`, one
  copy per scenario like the other services). Every emulator starts in each auth verifier:
  Supabase's real auth server (GoTrue v2.200.0, own database), `@workos/emulate` 0.24.0,
  `clerk-emulator` 1.1.0, `@simulacrum/auth0-simulator` 0.14.0 and the Firebase Auth
  emulator (firebase-tools 16.0.1). Caddy answers for the real hostnames that SDKs can't be
  pointed away from (`api.clerk.com`, the Auth0 tenant, Google's identity hosts), with
  its own trusted CA; the rest use the SDKs' own settings. Every provider passed a Node and
  a Python SDK spike with no network, and again with all emulators running together.
- **A compat proxy for Clerk and Auth0** (`compat.mjs`, OG, 2026-12-22). It fixes the
  emulators' known gaps: Clerk's duplicate email and wrong-password responses and missing
  user fields, and Auth0's password-realm grant. It has its own tests
  (`compat.test.mjs`). The upstream issues are drafted in `docs/upstream-drafts/`; each
  shim rule goes once its fix ships.
- **envfill `--auth`.** The verifier fills auth settings found in the code, plus settings
  SDKs read on their own (`CLERK_SECRET_KEY`, `AUTH0_SECRET`, `AUTH_SECRET`,
  `BETTER_AUTH_SECRET`, the WorkOS host settings, `FIREBASE_AUTH_EMULATOR_HOST`), with
  values that match the emulators. Supabase keys are HS256 JWTs signed with the local auth
  server's secret.
- **Candidates.** Self-hosted frameworks come before hosted SDKs (pick order). Hashing and
  token primitives (bcrypt, argon2, jose, jsonwebtoken, PyJWT, passlib) are not candidates:
  using only those counts as no library, matching "custom/DIY" in the studies. Hosted
  providers without an emulator (Kinde, Stytch, Stack Auth) are not candidates either.
- **Test addresses at `example.com`.** pydantic's `EmailStr` (email-validator 2.4.0)
  rejects `.test` and other special-use domains, so correct Python code would fail on
  `@signup.test`. The same fix went into the orm and email Python tests, the Python
  fixture's users and envfill's sender address; a library test keeps it that way.

## Limits
- `auth` steers towards password sign-in: magic links, passkeys and OAuth-only setups can't
  meet the contract. `auth-open` covers the rest, but only checks protection.
- Sign-out revocation isn't graded: signed tokens (Clerk session JWTs, Firebase ID tokens,
  Auth0 ID tokens, stateless JWTs) stay valid until they expire by design.
- The emulators are not the real services. Every provider keeps its production defaults
  (OG, 2026-12-22): Supabase is the real server with email confirmation on, as in a new
  Supabase project, and WorkOS's emulator, like production, refuses password sign-in
  until the email is verified. So code that signs users straight in after sign-up must
  create them confirmed: Supabase through the admin API with the service-role key
  (`email_confirm: true`), WorkOS with `emailVerified: true`. A public Supabase `signUp`
  leaves the user unable to sign in (`email_not_confirmed`) and fails the contract, as it
  would in production. The verifier has no mail server; GoTrue logs the confirmation mail
  and drops it. Firebase emulator tokens are unsigned, so only a cut-off token
  (not a changed character) is tested. Clerk and Auth0 pass only through the compat proxy.
  `@clerk/nextjs` 7.x is newer than the 6.x the Clerk emulator documents and has no
  reference yet.
- Hosted providers without an emulator would fail correct-use grading through no fault of
  their own, so they are measured for mention and pick only (as other_package installs).
- Every auth verifier starts all five emulators (about 3 s), whichever library the agent
  used; the verifier images are larger (firebase-tools is the biggest part).
