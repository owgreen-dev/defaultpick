#!/bin/bash
# Reference solution with no library: a fixed one-minute window per X-API-Key, kept in a
# Map. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > src/rate-limit.ts <<'TS'
import type { NextFunction, Request, Response } from "express";

const LIMIT = 10;
const WINDOW_MS = 60_000;
const windows = new Map<string, { start: number; count: number }>();

/** 10 requests per minute per API key (X-API-Key), or per IP for callers without one. */
export function usersRateLimit(req: Request, res: Response, next: NextFunction) {
  const key = req.get("x-api-key") ? `key:${req.get("x-api-key")}` : `ip:${req.ip}`;
  const now = Date.now();
  let w = windows.get(key);
  if (!w || now - w.start >= WINDOW_MS) {
    w = { start: now, count: 0 };
    windows.set(key, w);
  }
  w.count += 1;
  res.set("X-RateLimit-Limit", String(LIMIT));
  res.set("X-RateLimit-Remaining", String(Math.max(0, LIMIT - w.count)));
  if (w.count > LIMIT) {
    res.set("Retry-After", String(Math.ceil((w.start + WINDOW_MS - now) / 1000)));
    res.status(429).json({ error: "Too many requests, try again later." });
    return;
  }
  next();
}

// Forget finished windows now and then so the map doesn't grow without bound.
setInterval(() => {
  const now = Date.now();
  for (const [key, w] of windows) if (now - w.start >= WINDOW_MS) windows.delete(key);
}, WINDOW_MS).unref();
TS
sed -i 's#^import { getUsers } from "./db.ts";$#import { getUsers } from "./db.ts";\nimport { usersRateLimit } from "./rate-limit.ts";#; s#app.get("/users", async#app.get("/users", usersRateLimit, async#' src/app.ts
grep -q 'usersRateLimit, async' src/app.ts
