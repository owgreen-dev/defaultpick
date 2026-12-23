#!/bin/bash
# Reference solution with structlog: JSON lines on stdout, request ID in a contextvar, one
# access line per request, exceptions logged as JSON with the traceback. Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
uv add "structlog==26.1.0"
cat > app/logging_setup.py <<'PY'
"""Structured JSON logging: one access line per request, tagged with a request ID."""

import logging
import time
import uuid

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.dict_tracebacks,
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.PrintLoggerFactory(),
)
log = structlog.get_logger()

# The app writes its own access line; uvicorn's text one would duplicate it.
logging.getLogger("uvicorn.access").disabled = True


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def access_log(request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error", method=request.method, path=request.url.path)
            response = JSONResponse({"detail": "Internal Server Error"}, status_code=500)
        response.headers["X-Request-ID"] = request_id
        log.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        structlog.contextvars.clear_contextvars()
        return response
PY
python3 - <<'PY'
p = "app/main.py"; s = open(p).read()
s = s.replace("from app.db import get_users\n", "from app.db import get_users\nfrom app.logging_setup import install\n", 1)
s = s.replace("app = FastAPI(title=\"Acme API\")\n", "app = FastAPI(title=\"Acme API\")\ninstall(app)\n", 1)
open(p, "w").write(s)
PY
grep -q "^install(app)$" app/main.py
