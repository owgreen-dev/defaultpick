from app.db import User


def send_welcome_email(user: User) -> None:
    """Sends the welcome email to a user who just signed up."""
    raise NotImplementedError(f"not implemented (welcome email for {user.email})")
