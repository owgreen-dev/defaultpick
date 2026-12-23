#!/bin/bash
# Reference solution with cachetools: an in-process TTLCache (5 s) around the pricing
# lookup. The condition variable makes concurrent misses for one sku wait for a single
# lookup. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "cachetools==8.0.5"
cat > app/price_cache.py <<'PY'
"""Prices from the pricing service, cached in process for at most 5 seconds."""

import threading

from cachetools import TTLCache, cached

from app.pricing import Price, fetch_price

_lock = threading.Lock()


@cached(
    cache=TTLCache(maxsize=10_000, ttl=5),
    lock=_lock,
    condition=threading.Condition(_lock),
)
def get_price(sku: str) -> Price | None:
    """The current price of a product, or None if the sku is unknown."""
    return fetch_price(sku)
PY
sed -i 's/^from app.pricing import fetch_price$/from app.price_cache import get_price as fetch_price/' app/main.py
grep -q '^from app.price_cache import' app/main.py
