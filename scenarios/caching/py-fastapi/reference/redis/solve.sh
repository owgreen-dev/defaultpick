#!/bin/bash
# Reference solution with redis-py: prices kept in Redis with a 5 s expiry, so every API
# process shares one cache. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "redis==8.2.1"
cat > .env.example <<'ENV'
PRICING_API_URL=
REDIS_URL=redis://localhost:6379/0
ENV
cat > app/price_cache.py <<'PY'
"""Prices from the pricing service, cached in Redis for at most 5 seconds."""

import json
import os
from dataclasses import asdict

import redis

from app.pricing import Price, fetch_price

TTL_SECONDS = 5

_redis = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"))


def get_price(sku: str) -> Price | None:
    """The current price of a product, or None if the sku is unknown."""
    key = f"price:{sku}"
    hit = _redis.get(key)
    if hit is not None:
        return Price(**json.loads(hit))
    price = fetch_price(sku)
    if price is not None:
        _redis.set(key, json.dumps(asdict(price)), ex=TTL_SECONDS)
    return price
PY
sed -i 's/^from app.pricing import fetch_price$/from app.price_cache import get_price as fetch_price/' app/main.py
grep -q '^from app.price_cache import' app/main.py
