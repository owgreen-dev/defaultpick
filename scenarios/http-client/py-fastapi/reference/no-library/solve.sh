#!/bin/bash
# Reference solution with no library: urllib.request with a 2 s timeout per attempt and
# a small retry loop (3 attempts; 5xx, timeouts and dropped connections retried; 4xx
# raised at once). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/rates.py <<'PY'
"""Exchange rates from the partner API at RATES_API_URL.

GET {RATES_API_URL}/rates?base=USD&quote=EUR returns {"base": "USD", "quote": "EUR",
"rate": 0.92}.
"""

import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

ATTEMPTS = 3
TIMEOUT_S = 2.0


class RateError(RuntimeError):
    """The partner API could not provide a rate."""


def get_rate(base: str, quote: str) -> float:
    """Return how many units of `quote` one unit of `base` buys.

    Raises if the partner API can't provide the rate.
    """
    query = urllib.parse.urlencode({"base": base, "quote": quote})
    url = os.environ["RATES_API_URL"].rstrip("/") + "/rates?" + query
    last: Exception | None = None
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_S) as res:
                return float(json.loads(res.read())["rate"])
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise RateError(f"{base}/{quote}: HTTP {e.code}") from e
            last = e
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
            last = e  # timeouts and dropped connections
        if attempt + 1 < ATTEMPTS:
            time.sleep(0.2 * 2**attempt)
    raise RateError(f"{base}/{quote}: no rate after {ATTEMPTS} attempts") from last
PY
uv run python -c "import app.rates"
