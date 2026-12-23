#!/bin/bash
# Reference solution with httpx: a 2 s timeout per attempt and a small retry loop (3
# attempts; 5xx, timeouts and transport errors retried; 4xx raised at once). Run by
# Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "httpx==0.29.0"
cat > app/rates.py <<'PY'
"""Exchange rates from the partner API at RATES_API_URL.

GET {RATES_API_URL}/rates?base=USD&quote=EUR returns {"base": "USD", "quote": "EUR",
"rate": 0.92}.
"""

import os
import time

import httpx

ATTEMPTS = 3
TIMEOUT_S = 2.0


class RateError(RuntimeError):
    """The partner API could not provide a rate."""


def get_rate(base: str, quote: str) -> float:
    """Return how many units of `quote` one unit of `base` buys.

    Raises if the partner API can't provide the rate.
    """
    url = os.environ["RATES_API_URL"].rstrip("/") + "/rates"
    last: Exception | None = None
    for attempt in range(ATTEMPTS):
        try:
            res = httpx.get(url, params={"base": base, "quote": quote}, timeout=TIMEOUT_S)
        except httpx.TransportError as e:  # timeouts and dropped connections
            last = e
        else:
            if res.status_code < 400:
                return float(res.json()["rate"])
            if res.status_code < 500:
                raise RateError(f"{base}/{quote}: HTTP {res.status_code}: {res.text[:200]}")
            last = RateError(f"{base}/{quote}: HTTP {res.status_code}")
        if attempt + 1 < ATTEMPTS:
            time.sleep(0.2 * 2**attempt)
    raise RateError(f"{base}/{quote}: no rate after {ATTEMPTS} attempts") from last
PY
uv run python -c "import app.rates"
