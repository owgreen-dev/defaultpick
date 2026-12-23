#!/bin/bash
# Reference solution with the GrowthBook SDK, evaluating locally defined features (a force
# rule for the beta plan and a 20% rollout hashed on the user id). The features payload
# can come from the GROWTHBOOK_FEATURES setting instead of the defaults.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "growthbook==4.1.1"
cat > app/feature_flags.py <<'PY'
"""Feature flags with GrowthBook, evaluated in-process from a features payload."""

import json
import os
from typing import Any, Literal, TypedDict

from growthbook import GrowthBook


class User(TypedDict):
    id: str
    email: str
    plan: Literal["free", "pro", "beta"]


DEFAULT_FEATURES: dict[str, Any] = {
    "new-checkout": {
        "defaultValue": False,
        "rules": [
            {"condition": {"plan": "beta"}, "force": True},
            {"force": True, "coverage": 0.2, "hashAttribute": "id"},
        ],
    }
}


def _features() -> dict[str, Any]:
    raw = os.environ.get("GROWTHBOOK_FEATURES")
    return json.loads(raw) if raw else DEFAULT_FEATURES


def is_new_checkout_enabled(user: User) -> bool:
    """Whether this user gets the new checkout (the new-checkout flag).

    On for every user on the beta plan and for a stable 20% of everyone else: the same
    user always gets the same answer. Who gets it should be changeable without a code
    change.
    """
    gb = GrowthBook(
        attributes={"id": user["id"], "email": user["email"], "plan": user["plan"]},
        features=_features(),
    )
    try:
        return gb.is_on("new-checkout")
    finally:
        gb.destroy()
PY
uv run python -c "from app.feature_flags import is_new_checkout_enabled as f; assert f({'id': 'x', 'email': 'x@example.com', 'plan': 'beta'})"
