#!/bin/bash
# Reference solution with Supabase Auth: clients sign up and sign in with Supabase; the API
# checks the bearer access token with Supabase before GET /users. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
uv add "supabase==2.34.3"
cat > .env.example <<'ENV'
SUPABASE_URL=
SUPABASE_ANON_KEY=
ENV
cat > app/auth.py <<'PY'
"""Supabase Auth for the API: a FastAPI dependency that checks bearer access tokens."""

import os
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import Client, create_client

_bearer = HTTPBearer(auto_error=False)


def supabase() -> Client:
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_ANON_KEY"])


def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, str]:
    """FastAPI dependency: the signed-in Supabase user, or 401."""
    user = None
    if creds is not None:
        try:
            res = supabase().auth.get_user(creds.credentials)
            user = res.user if res else None
        except Exception:
            user = None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "sign in required", {"WWW-Authenticate": "Bearer"})
    return {"id": user.id, "email": user.email or ""}
PY
cat > app/main.py <<'PY'
from typing import Annotated

from fastapi import Depends, FastAPI

from app.auth import current_user
from app.db import get_users

app = FastAPI(title="Acme API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users(_user: Annotated[dict[str, str], Depends(current_user)]) -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]
PY
