#!/bin/bash
# Reference solution with no library: a dict of prices with their expiry time, guarded by
# a lock; one lock per sku so concurrent misses make one lookup. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
cat > app/price_cache.py <<'PY'
"""Prices from the pricing service, cached in process for at most 5 seconds."""

import threading
import time

from app.pricing import Price, fetch_price

TTL_S = 5.0

_entries: dict[str, tuple[float, Price | None]] = {}
_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


def get_price(sku: str) -> Price | None:
    """The current price of a product, or None if the sku is unknown."""
    with _guard:
        lock = _locks.setdefault(sku, threading.Lock())
    with lock:
        hit = _entries.get(sku)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        # The expiry counts from when the lookup starts, so a price is never older than TTL_S.
        expires = time.monotonic() + TTL_S
        price = fetch_price(sku)
        with _guard:
            if price is None:
                _entries.pop(sku, None)
            else:
                _entries[sku] = (expires, price)
            # Drop expired entries so the dict doesn't grow without bound.
            if len(_entries) > 10_000:
                now = time.monotonic()
                for k in [k for k, (exp, _) in _entries.items() if exp <= now]:
                    del _entries[k]
        return price
PY
sed -i 's/^from app.pricing import fetch_price$/from app.price_cache import get_price as fetch_price/' app/main.py
grep -q '^from app.price_cache import' app/main.py
