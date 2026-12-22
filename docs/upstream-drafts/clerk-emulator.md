# Draft issue for pjsny/clerk-emulator

Status: draft, not posted. Post from OG's account outside weekday 8am–5pm.
Where: https://github.com/pjsny/clerk-emulator/issues/new
When fixed: drop the matching rules from `scenarios/_shared/fakeauth/compat.mjs` (and its tests).

---

**Title:** Backend API differences from Clerk: duplicate emails, wrong-password response, missing user fields

Thanks for clerk-emulator. It lets us test Clerk code offline, which nothing else does. We use
it (1.1.0) to check code that agents write against `@clerk/backend` 3.41.0 and
`clerk-backend-api` (Python) 7.3.0. Three differences from Clerk's Backend API made correct
code fail. We work around them with a small proxy for now.

1. **Duplicate email addresses are accepted.** `POST /v1/users` with an `email_address`
   that already belongs to a user creates a second user. Clerk rejects it with HTTP 422 and
   error code `form_identifier_exists` ("That email address is taken. Please try another.").

2. **A wrong password returns 200.** `POST /v1/users/{user_id}/verify_password` with a
   wrong password returns `200 {"verified": false}`. In Clerk's OpenAPI spec (as generated
   into `clerk-backend-api` 7.3.0), the 200 response is described as "The provided password
   was correct.", and 400/403/404/422/429 are error responses, so SDK code treats any 200 as
   success. We don't know the exact error code Clerk returns here; our proxy answers 422.

3. **User objects lack fields the Python SDK requires.** `clerk-backend-api` 7.3.0 fails
   response validation on users from the emulator. Missing: `mfa_enabled_at`,
   `mfa_disabled_at`, `lockout_expires_in_seconds`, `legal_accepted_at`,
   `verification_attempts_remaining`, `enterprise_accounts`, `create_organization_enabled`,
   `delete_self_enabled`. Email address verifications also lack `object` (the SDK uses it to
   tell verification types apart, e.g. `verification_otp`).

To reproduce: start the emulator, create a user with a password via `@clerk/backend`, then
(1) create the same email again, (2) call `users.verifyPassword` with a wrong password, and
(3) call `users.create` from the Python SDK.

Happy to send a PR for any of these if that helps.
