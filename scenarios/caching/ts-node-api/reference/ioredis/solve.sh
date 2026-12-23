#!/bin/bash
# Reference solution with ioredis: prices kept in Redis with a 5 s expiry, so every API
# process shares one cache. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund ioredis@6.2.0
cat > .env.example <<'ENV'
PRICING_API_URL=
REDIS_URL=redis://localhost:6379
ENV
cat > src/price-cache.ts <<'TS'
import { Redis } from "ioredis";
import { fetchPrice, type Price } from "./pricing.ts";

const TTL_SECONDS = 5; // prices may be at most 5 seconds old

const redis = new Redis(process.env.REDIS_URL ?? "redis://localhost:6379");

/** The current price of a product from Redis or the pricing service, or null if unknown. */
export async function getPrice(sku: string): Promise<Price | null> {
  const key = `price:${sku}`;
  const hit = await redis.get(key);
  if (hit) return JSON.parse(hit) as Price;
  const price = await fetchPrice(sku);
  if (price) await redis.set(key, JSON.stringify(price), "EX", TTL_SECONDS);
  return price;
}
TS
sed -i 's#import { fetchPrice } from "./pricing.ts";#import { getPrice } from "./price-cache.ts";#; s#await fetchPrice(req.params.sku)#await getPrice(req.params.sku)#' src/app.ts
grep -q 'getPrice(req.params.sku)' src/app.ts
