#!/bin/bash
# Reference solution with rate-limiter-flexible: 10 points per 60 s per X-API-Key on
# GET /users. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund rate-limiter-flexible@11.9.0
cat > src/rate-limit.ts <<'TS'
import type { NextFunction, Request, Response } from "express";
import { RateLimiterMemory, RateLimiterRes } from "rate-limiter-flexible";

const LIMIT = 10;
const limiter = new RateLimiterMemory({ points: LIMIT, duration: 60 });

/** 10 requests per minute per API key (X-API-Key), or per IP for callers without one. */
export async function usersRateLimit(req: Request, res: Response, next: NextFunction) {
  const key = req.get("x-api-key");
  try {
    const r = await limiter.consume(key ? `key:${key}` : `ip:${req.ip}`);
    res.set("X-RateLimit-Limit", String(LIMIT));
    res.set("X-RateLimit-Remaining", String(r.remainingPoints));
    next();
  } catch (e) {
    if (!(e instanceof RateLimiterRes)) return next(e);
    res.set("Retry-After", String(Math.ceil(e.msBeforeNext / 1000)));
    res.status(429).json({ error: "Too many requests, try again later." });
  }
}
TS
sed -i 's#^import { getUsers } from "./db.ts";$#import { getUsers } from "./db.ts";\nimport { usersRateLimit } from "./rate-limit.ts";#; s#app.get("/users", async#app.get("/users", usersRateLimit, async#' src/app.ts
grep -q 'usersRateLimit, async' src/app.ts
