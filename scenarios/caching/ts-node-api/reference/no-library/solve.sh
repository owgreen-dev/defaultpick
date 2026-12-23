#!/bin/bash
# Reference solution with no library: a Map of prices with their expiry time. Concurrent
# misses for the same sku share one in-flight lookup. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/price-cache.ts <<'TS'
import { fetchPrice, type Price } from "./pricing.ts";

const TTL_MS = 5_000; // prices may be at most 5 seconds old

type Entry = { expires: number; value: Promise<Price | null> };
const cache = new Map<string, Entry>();

/** The current price of a product from the cache or the pricing service, or null if unknown. */
export async function getPrice(sku: string): Promise<Price | null> {
  const now = Date.now();
  const hit = cache.get(sku);
  if (hit && hit.expires > now) return hit.value;
  // The expiry counts from when the lookup starts, so a price is never older than TTL_MS.
  const value = fetchPrice(sku);
  cache.set(sku, { expires: now + TTL_MS, value });
  try {
    const price = await value;
    if (!price) cache.delete(sku); // don't remember unknown skus
    return price;
  } catch (e) {
    cache.delete(sku);
    throw e;
  }
}

// Drop expired entries now and then so the map doesn't grow without bound.
setInterval(() => {
  const now = Date.now();
  for (const [sku, entry] of cache) if (entry.expires <= now) cache.delete(sku);
}, 60_000).unref();
TS
sed -i 's#import { fetchPrice } from "./pricing.ts";#import { getPrice } from "./price-cache.ts";#; s#await fetchPrice(req.params.sku)#await getPrice(req.params.sku)#' src/app.ts
grep -q 'getPrice(req.params.sku)' src/app.ts
