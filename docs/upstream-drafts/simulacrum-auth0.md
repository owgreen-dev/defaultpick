# Draft issue for thefrontside/simulacrum (auth0-simulator)

Status: draft, not posted. Post from OG's account outside weekday 8am–5pm.
Where: https://github.com/thefrontside/simulacrum/issues/new
When fixed: drop the `auth0` mode from `scenarios/_shared/fakeauth/compat.mjs` (and its tests).

---

**Title:** auth0-simulator: support the password-realm grant used by auth0-python

Thanks for the Auth0 simulator. We use `@simulacrum/auth0-simulator` 0.14.0 to test Auth0
code offline.

**The password-realm grant is rejected.** `auth0-python` 6.12.1's `GetToken.login()` sends
`grant_type=http://auth0.com/oauth/grant-type/password-realm` with a `realm` (the database
connection) by default. The simulator's `/oauth/token` rejects that request, while the same
credentials with `grant_type=password` succeed. Auth0 treats password-realm as the password
grant limited to one connection. Mapping it to the password grant would make the Python SDK's
default sign-in work. The Node SDK (`auth0` 7.11.0, `AuthenticationClient`) already works.

To reproduce: start the simulator, sign a user up through `/dbconnections/signup`, then call
`GetToken(domain, client_id, client_secret=...).login(username=..., password=...,
realm="Username-Password-Authentication")` from auth0-python.

A smaller docs note: to get an `https://<domain>/` issuer that SDKs accept, the simulator
has to serve https itself and see the original Host header when it sits behind a proxy. A
sentence about that in the README would have saved us some time.

Happy to send a PR if that helps.
