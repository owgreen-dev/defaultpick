#!/bin/bash
# Reference solution without a library: rules in a JSON setting (FEATURE_FLAGS env var,
# defaults in code) and a SHA-256 bucket per flag and user for the percentage rollout.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/feature_flags.py <<'PY'
"""Feature flags: rules come from the FEATURE_FLAGS setting (JSON), so the audience can
change without a code change; evaluation happens in-process."""

import hashlib
import json
import os
from typing import Literal, TypedDict


class User(TypedDict):
    id: str
    email: str
    plan: Literal["free", "pro", "beta"]


class Rule(TypedDict, total=False):
    plans: list[str]  # users on these plans always get the flag
    percent: float  # share of the remaining users, 0-100, sticky per user


DEFAULT_RULES: dict[str, Rule] = {"new-checkout": {"plans": ["beta"], "percent": 20}}


def _rules() -> dict[str, Rule]:
    raw = os.environ.get("FEATURE_FLAGS")
    return json.loads(raw) if raw else DEFAULT_RULES


def _bucket(flag: str, user_id: str) -> float:
    """A stable number in [0, 100) for this flag and user."""
    digest = hashlib.sha256(f"{flag}:{user_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64 * 100


def is_enabled(flag: str, user: User) -> bool:
    rule = _rules().get(flag)
    if rule is None:
        return False
    if user["plan"] in rule.get("plans", []):
        return True
    return _bucket(flag, user["id"]) < rule.get("percent", 0)


def is_new_checkout_enabled(user: User) -> bool:
    """Whether this user gets the new checkout (the new-checkout flag).

    On for every user on the beta plan and for a stable 20% of everyone else: the same
    user always gets the same answer. Who gets it should be changeable without a code
    change.
    """
    return is_enabled("new-checkout", user)
PY
python -c "from app.feature_flags import is_new_checkout_enabled as f; assert f({'id': 'x', 'email': 'x@example.com', 'plan': 'beta'})"
