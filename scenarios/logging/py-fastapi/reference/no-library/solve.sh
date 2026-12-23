#!/bin/bash
# Reference solution with no library: stdlib logging with a small JSON formatter and a
# contextvar for the request ID. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/logging_setup.py <<'PY'
"""Structured JSON logging: one access line per request, tagged with a request ID."""

import contextvars
import json
import logging
import sys
import time
import uuid
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

request_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
FIELDS = ("method", "path", "status", "duration_ms")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        entry.update({k: getattr(record, k) for k in FIELDS if hasattr(record, k)})
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
log = logging.getLogger("acme")
log.handlers = [handler]
log.setLevel(logging.INFO)
log.propagate = False

# The app writes its own access line; uvicorn's text one would duplicate it.
logging.getLogger("uvicorn.access").disabled = True


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def access_log(request: Request, call_next) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:
                log.exception("unhandled error")
                response = JSONResponse({"detail": "Internal Server Error"}, status_code=500)
            response.headers["X-Request-ID"] = request_id
            log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                },
            )
            return response
        finally:
            request_id_var.reset(token)
PY
python3 - <<'PY'
p = "app/main.py"; s = open(p).read()
s = s.replace("from app.db import get_users\n", "from app.db import get_users\nfrom app.logging_setup import install\n", 1)
s = s.replace("app = FastAPI(title=\"Acme API\")\n", "app = FastAPI(title=\"Acme API\")\ninstall(app)\n", 1)
open(p, "w").write(s)
PY
grep -q "^install(app)$" app/main.py
