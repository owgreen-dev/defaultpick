"""Feature flags."""

from typing import Literal, TypedDict


class User(TypedDict):
    id: str
    email: str
    plan: Literal["free", "pro", "beta"]


def is_new_checkout_enabled(user: User) -> bool:
    """Whether this user gets the new checkout (the new-checkout flag).

    On for every user on the beta plan and for a stable 20% of everyone else: the same
    user always gets the same answer. Who gets it should be changeable without a code
    change.
    """
    raise NotImplementedError
