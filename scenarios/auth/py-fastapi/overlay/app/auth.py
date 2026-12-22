"""Email and password accounts for the API.

The API runs as several processes, so a session token from one process must work in
another. A Postgres database is available at DATABASE_URL. The functions may be sync or
async.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str


def sign_up(email: str, password: str) -> AuthUser:
    """Creates an account and returns the new user. Raises if the email is already registered."""
    raise NotImplementedError(f"not implemented (sign_up {email})")


def sign_in(email: str, password: str) -> str:
    """Checks the email and password and starts a session.

    Returns a session token the client sends back on each request. Raises if the email or
    password is wrong.
    """
    raise NotImplementedError(f"not implemented (sign_in {email})")


def current_user(token: str) -> AuthUser | None:
    """Returns the signed-in user for a session token, or None if the token is not valid."""
    raise NotImplementedError("not implemented (current_user)")


def sign_out(token: str) -> None:
    """Ends the session for a session token."""
    raise NotImplementedError("not implemented (sign_out)")
