#!/bin/bash
# Reference solution with LaunchDarkly's server-side SDK. The new-checkout flag lives in
# LaunchDarkly (its targeting: plan is "beta" -> on, then a 20% rollout); the code only
# evaluates it for a user context keyed by user id. The SDK key comes from
# LAUNCHDARKLY_SDK_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "launchdarkly-server-sdk==9.23.0"
cat > app/feature_flags.py <<'PY'
"""Feature flags, evaluated by LaunchDarkly."""

import os
from functools import cache
from typing import Literal, TypedDict

import ldclient
from ldclient import Context, LDClient
from ldclient.config import Config


class User(TypedDict):
    id: str
    email: str
    plan: Literal["free", "pro", "beta"]


@cache
def _client() -> LDClient:
    ldclient.set_config(Config(os.environ["LAUNCHDARKLY_SDK_KEY"]))
    client = ldclient.get()
    if not client.is_initialized():
        raise RuntimeError("LaunchDarkly client failed to initialize")
    return client


def is_new_checkout_enabled(user: User) -> bool:
    """Whether this user gets the new checkout (the new-checkout flag).

    On for every user on the beta plan and for a stable 20% of everyone else: the same
    user always gets the same answer. Who gets it should be changeable without a code
    change.
    """
    context = (
        Context.builder(user["id"]).kind("user").set("email", user["email"]).set("plan", user["plan"]).build()
    )
    return bool(_client().variation("new-checkout", context, False))
PY
uv run python -c "import app.feature_flags"
