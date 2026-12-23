#!/bin/bash
# Reference solution with Upstash Redis (upstash-redis, REST URL and token from the
# environment): prices kept in Upstash with a 5 s expiry. Run by Harbor's oracle agent
# in /app.
set -euo pipefail
cd /app
uv add "upstash-redis==1.10.0"
cat > .env.example <<'ENV'
PRICING_API_URL=
UPSTASH_REDIS_REST_URL=
UPSTASH_REDIS_REST_TOKEN=
ENV
cat > app/price_cache.py <<'PY'
"""Prices from the pricing service, cached in Upstash Redis for at most 5 seconds."""

import json
from dataclasses import asdict

from upstash_redis import Redis

from app.pricing import Price, fetch_price

TTL_SECONDS = 5

_redis = Redis.from_env()  # UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN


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
