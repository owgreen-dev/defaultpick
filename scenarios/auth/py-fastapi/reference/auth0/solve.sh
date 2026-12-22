#!/bin/bash
# Reference solution with Auth0 (auth0-python; tenant domain and application keys from the
# environment): Auth0 stores the accounts and checks passwords; the API verifies the ID
# tokens Auth0 signs. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "auth0-python==6.12.1"
cat > .env.example <<'ENV'
AUTH0_DOMAIN=
AUTH0_CLIENT_ID=
AUTH0_CLIENT_SECRET=
ENV
cat > app/auth.py <<'PY'
"""Email and password accounts for the API, on Auth0 (database connection).

Session tokens are ID tokens signed by Auth0, so any process of the API can verify them.
"""

import os
from dataclasses import dataclass

from auth0.authentication import Database, GetToken
from auth0.authentication.token_verifier import AsymmetricSignatureVerifier, TokenVerifier

CONNECTION = "Username-Password-Authentication"


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str


def _settings() -> tuple[str, str, str]:
    return os.environ["AUTH0_DOMAIN"], os.environ["AUTH0_CLIENT_ID"], os.environ["AUTH0_CLIENT_SECRET"]


def sign_up(email: str, password: str) -> AuthUser:
    """Creates an account and returns the new user. Raises if the email is already registered."""
    domain, client_id, _ = _settings()
    res = Database(domain, client_id).signup(email=email, password=password, connection=CONNECTION)
    return AuthUser(f"auth0|{res['_id']}", res.get("email", email))


def sign_in(email: str, password: str) -> str:
    """Checks the email and password and starts a session.

    Returns a session token the client sends back on each request. Raises if the email or
    password is wrong.
    """
    domain, client_id, client_secret = _settings()
    tokens = GetToken(domain, client_id, client_secret=client_secret).login(
        username=email, password=password, realm=CONNECTION, scope="openid profile email"
    )
    return tokens["id_token"]


def current_user(token: str) -> AuthUser | None:
    """Returns the signed-in user for a session token, or None if the token is not valid."""
    domain, client_id, _ = _settings()
    verifier = TokenVerifier(
        signature_verifier=AsymmetricSignatureVerifier(f"https://{domain}/.well-known/jwks.json"),
        issuer=f"https://{domain}/",
        audience=client_id,
    )
    try:
        claims = verifier.verify(token)
    except Exception:
        return None
    return AuthUser(claims["sub"], claims.get("email", ""))


def sign_out(token: str) -> None:
    """Ends the session for a session token.

    ID tokens can't be revoked; they expire on their own. Clients drop the token.
    """
PY
