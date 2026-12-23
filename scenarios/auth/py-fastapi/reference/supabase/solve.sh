#!/bin/bash
# Reference solution with Supabase Auth (supabase-py; project URL, anon key and service
# role key from the environment). Sessions are Supabase access tokens. Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
uv add "supabase==2.34.3"
cat > .env.example <<'ENV'
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
ENV
cat > app/auth.py <<'PY'
"""Email and password accounts for the API, on Supabase Auth.

Session tokens are Supabase access tokens, so any process of the API can check them.
"""

import os
from dataclasses import dataclass

from supabase import Client, create_client
from supabase_auth.errors import AuthApiError


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str


def _supabase(key_name: str = "SUPABASE_ANON_KEY") -> Client:
    # A fresh client per call: the API keeps no session state of its own.
    return create_client(os.environ["SUPABASE_URL"], os.environ[key_name])


def sign_up(email: str, password: str) -> AuthUser:
    """Creates an account and returns the new user. Raises if the email is already registered."""
    # Supabase projects require email confirmation by default, so a public sign_up() leaves
    # the account unable to sign in until the user clicks the emailed link. The API signs
    # users straight in, so it creates them already confirmed through the admin API.
    admin = _supabase("SUPABASE_SERVICE_ROLE_KEY")
    try:
        res = admin.auth.admin.create_user(
            {"email": email, "password": password, "email_confirm": True}
        )
    except AuthApiError as e:
        if e.code == "email_exists" or e.status == 422:
            raise ValueError("That email is already registered") from e
        raise
    return AuthUser(res.user.id, res.user.email or email)


def sign_in(email: str, password: str) -> str:
    """Checks the email and password and starts a session.

    Returns a session token the client sends back on each request. Raises if the email or
    password is wrong.
    """
    res = _supabase().auth.sign_in_with_password({"email": email, "password": password})
    if res.session is None:
        raise ValueError("Wrong email or password")
    return res.session.access_token


def current_user(token: str) -> AuthUser | None:
    """Returns the signed-in user for a session token, or None if the token is not valid."""
    try:
        res = _supabase().auth.get_user(token)
    except Exception:
        return None
    if res is None or res.user is None:
        return None
    return AuthUser(res.user.id, res.user.email or "")


def sign_out(token: str) -> None:
    """Ends the session for a session token."""
    try:
        _supabase().auth.admin.sign_out(token)
    except Exception:
        pass  # an already-invalid token has no session to end
PY
