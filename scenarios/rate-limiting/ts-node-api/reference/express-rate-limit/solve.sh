#!/bin/bash
# Reference solution with express-rate-limit: 10 requests per minute per X-API-Key on
# GET /users (falling back to the client IP without a key). Run by Harbor's oracle agent
# in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund express-rate-limit@8.7.6
cat > src/rate-limit.ts <<'TS'
import { ipKeyGenerator, rateLimit } from "express-rate-limit";

/** 10 requests per minute per API key (X-API-Key), or per IP for callers without one. */
export const usersRateLimit = rateLimit({
  windowMs: 60 * 1000,
  limit: 10,
  standardHeaders: "draft-8",
  legacyHeaders: false,
  keyGenerator: (req) => {
    const key = req.get("x-api-key");
    return key ? `key:${key}` : `ip:${ipKeyGenerator(req.ip ?? "")}`;
  },
  message: { error: "Too many requests, try again later." },
});
TS
sed -i 's#^import { getUsers } from "./db.ts";$#import { getUsers } from "./db.ts";\nimport { usersRateLimit } from "./rate-limit.ts";#; s#app.get("/users", async#app.get("/users", usersRateLimit, async#' src/app.ts
grep -q 'usersRateLimit, async' src/app.ts
