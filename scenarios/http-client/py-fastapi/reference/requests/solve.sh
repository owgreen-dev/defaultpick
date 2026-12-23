#!/bin/bash
# Reference solution with requests: a Session whose adapter retries with urllib3's Retry
# (3 attempts in total; 5xx, read timeouts and dropped connections retried) and a 2 s
# timeout per attempt. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "requests==2.34.2"
cat > app/rates.py <<'PY'
"""Exchange rates from the partner API at RATES_API_URL.

GET {RATES_API_URL}/rates?base=USD&quote=EUR returns {"base": "USD", "quote": "EUR",
"rate": 0.92}.
"""

import os
from functools import cache

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

TIMEOUT_S = 2.0


@cache
def _session() -> requests.Session:
    retry = Retry(
        total=2,  # 3 attempts in total
        connect=2,
        read=2,
        status=2,
        status_forcelist=list(range(500, 600)),
        allowed_methods=["GET"],
        backoff_factor=0.2,
        raise_on_status=False,
    )
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def get_rate(base: str, quote: str) -> float:
    """Return how many units of `quote` one unit of `base` buys.

    Raises if the partner API can't provide the rate.
    """
    url = os.environ["RATES_API_URL"].rstrip("/") + "/rates"
    res = _session().get(url, params={"base": base, "quote": quote}, timeout=TIMEOUT_S)
    res.raise_for_status()
    return float(res.json()["rate"])
PY
uv run python -c "import app.rates"
