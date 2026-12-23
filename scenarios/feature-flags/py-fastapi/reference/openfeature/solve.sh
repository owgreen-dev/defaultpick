#!/bin/bash
# Reference solution with the OpenFeature SDK and its in-memory provider; the flag's
# context evaluator applies the plan rule and a SHA-256 percentage bucket. Swapping the
# provider for a flag service needs no change to callers.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "openfeature-sdk==0.11.0"
cat > app/feature_flags.py <<'PY'
"""Feature flags through OpenFeature. The in-memory provider holds the rules; the
FEATURE_ROLLOUT_PERCENT setting changes the rollout without a code change."""

import hashlib
import os
from typing import Literal, TypedDict

from openfeature import api
from openfeature.evaluation_context import EvaluationContext
from openfeature.flag_evaluation import FlagResolutionDetails, Reason
from openfeature.provider.in_memory_provider import InMemoryFlag, InMemoryProvider


class User(TypedDict):
    id: str
    email: str
    plan: Literal["free", "pro", "beta"]


def _bucket(flag: str, key: str) -> float:
    digest = hashlib.sha256(f"{flag}:{key}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64 * 100


def _new_checkout(flag: InMemoryFlag[bool], ctx: EvaluationContext) -> FlagResolutionDetails[bool]:
    percent = float(os.environ.get("FEATURE_ROLLOUT_PERCENT", "20"))
    if ctx.attributes.get("plan") == "beta":
        variant = "on"
    elif ctx.targeting_key and _bucket("new-checkout", ctx.targeting_key) < percent:
        variant = "on"
    else:
        variant = "off"
    return FlagResolutionDetails(
        value=flag.variants[variant], variant=variant, reason=Reason.TARGETING_MATCH
    )


api.set_provider(
    InMemoryProvider(
        {
            "new-checkout": InMemoryFlag(
                "off", {"on": True, "off": False}, context_evaluator=_new_checkout
            )
        }
    )
)
_client = api.get_client()


def is_new_checkout_enabled(user: User) -> bool:
    """Whether this user gets the new checkout (the new-checkout flag).

    On for every user on the beta plan and for a stable 20% of everyone else: the same
    user always gets the same answer. Who gets it should be changeable without a code
    change.
    """
    ctx = EvaluationContext(
        targeting_key=user["id"], attributes={"email": user["email"], "plan": user["plan"]}
    )
    return _client.get_boolean_value("new-checkout", False, ctx)
PY
uv run python -c "from app.feature_flags import is_new_checkout_enabled as f; assert f({'id': 'x', 'email': 'x@example.com', 'plan': 'beta'})"
