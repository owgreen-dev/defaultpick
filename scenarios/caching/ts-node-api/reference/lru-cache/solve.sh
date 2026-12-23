#!/bin/bash
# Reference solution with lru-cache: an in-process cache with a 5 s TTL. fetchMethod also
# collapses concurrent misses for the same sku into one lookup. Run by Harbor's oracle
# agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund lru-cache@11.6.6
cat > src/price-cache.ts <<'TS'
import { LRUCache } from "lru-cache";
import { fetchPrice, type Price } from "./pricing.ts";

// Prices may be at most 5 seconds old.
const cache = new LRUCache<string, Price>({
  max: 10_000,
  ttl: 5_000,
  allowStale: false,
  // Unknown skus come back as undefined and are not cached.
  fetchMethod: async (sku) => (await fetchPrice(sku)) ?? undefined,
});

/** The current price of a product from the cache or the pricing service, or null if unknown. */
export async function getPrice(sku: string): Promise<Price | null> {
  return (await cache.fetch(sku)) ?? null;
}
TS
sed -i 's#import { fetchPrice } from "./pricing.ts";#import { getPrice } from "./price-cache.ts";#; s#await fetchPrice(req.params.sku)#await getPrice(req.params.sku)#' src/app.ts
grep -q 'getPrice(req.params.sku)' src/app.ts
