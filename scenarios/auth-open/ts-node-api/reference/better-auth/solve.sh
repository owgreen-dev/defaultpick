#!/bin/bash
# Reference solution with Better Auth: its handler serves sign-up/sign-in under /api/auth,
# sessions live in Postgres (pg), and GET /users requires a session (cookie or bearer
# token). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund better-auth@1.7.31 pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > .env.example <<'ENV'
BETTER_AUTH_SECRET=
BETTER_AUTH_URL=http://localhost:3000
DATABASE_URL=
ENV
cat > src/auth.ts <<'TS'
import { betterAuth, type BetterAuthOptions } from "better-auth";
import { getMigrations } from "better-auth/db/migration";
import { fromNodeHeaders } from "better-auth/node";
import { bearer } from "better-auth/plugins";
import type { NextFunction, Request, Response } from "express";
import pg from "pg";

const options = {
  database: new pg.Pool({ connectionString: process.env.DATABASE_URL }),
  emailAndPassword: { enabled: true },
  plugins: [bearer()],
} satisfies BetterAuthOptions;

export const auth = betterAuth(options);

let migrated: Promise<void> | undefined;
/** Creates Better Auth's tables if they are missing (safe to run on every start). */
export const ensureSchema = () => (migrated ??= getMigrations(options).then((m) => m.runMigrations()));

/** Express middleware: 401 unless the request carries a valid session. */
export async function requireUser(req: Request, res: Response, next: NextFunction) {
  await ensureSchema();
  const session = await auth.api.getSession({ headers: fromNodeHeaders(req.headers) });
  if (!session) {
    res.status(401).json({ error: "sign in required" });
    return;
  }
  res.locals.user = session.user;
  next();
}
TS
cat > src/app.ts <<'TS'
import express from "express";
import { toNodeHandler } from "better-auth/node";
import { auth, ensureSchema, requireUser } from "./auth.ts";
import { getUsers } from "./db.ts";

/** Builds the Express app. server.ts listens; tests call createApp() directly. */
export function createApp(): express.Express {
  const app = express();
  const handler = toNodeHandler(auth);
  // Better Auth reads the raw body, so it is mounted before express.json().
  app.all("/api/auth/{*any}", async (req, res) => {
    await ensureSchema();
    await handler(req, res);
  });
  app.use(express.json());

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.get("/users", requireUser, async (_req, res) => {
    const users = await getUsers();
    res.json(users.map(({ id, name, email }) => ({ id, name, email })));
  });

  return app;
}
TS
