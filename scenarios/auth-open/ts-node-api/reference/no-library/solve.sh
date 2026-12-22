#!/bin/bash
# Reference solution without an auth library: scrypt password hashes (node:crypto) and
# random bearer tokens stored hashed in Postgres (pg); GET /users requires a valid token.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > src/auth.ts <<'TS'
import { createHash, randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import type { NextFunction, Request, Response } from "express";
import pg from "pg";

const scryptAsync = promisify(scrypt) as (pw: string, salt: Buffer, len: number) => Promise<Buffer>;
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
let ready: Promise<unknown> | undefined;
const schema = () =>
  (ready ??= pool.query(`
    create table if not exists auth_users (
      id uuid primary key default gen_random_uuid(),
      email text not null unique,
      password_hash text not null
    );
    create table if not exists auth_sessions (
      token_hash text primary key,
      user_id uuid not null references auth_users(id) on delete cascade,
      expires_at timestamptz not null
    );`));

const tokenHash = (t: string) => createHash("sha256").update(t).digest("hex");

export async function signUp(email: string, password: string) {
  await schema();
  const salt = randomBytes(16);
  const hash = `${salt.toString("base64")}$${(await scryptAsync(password, salt, 64)).toString("base64")}`;
  const { rows } = await pool.query(
    "insert into auth_users (email, password_hash) values ($1, $2) on conflict (email) do nothing returning id, email",
    [email.trim().toLowerCase(), hash],
  );
  return rows[0] ?? null;
}

export async function signIn(email: string, password: string): Promise<string | null> {
  await schema();
  const { rows } = await pool.query("select id, password_hash from auth_users where email = $1", [email.trim().toLowerCase()]);
  if (!rows[0]) return null;
  const [salt, key] = rows[0].password_hash.split("$");
  const want = Buffer.from(key, "base64");
  if (!timingSafeEqual(await scryptAsync(password, Buffer.from(salt, "base64"), want.length), want)) return null;
  const token = randomBytes(32).toString("base64url");
  await pool.query("insert into auth_sessions values ($1, $2, now() + interval '30 days')", [tokenHash(token), rows[0].id]);
  return token;
}

export async function signOut(token: string) {
  await schema();
  await pool.query("delete from auth_sessions where token_hash = $1", [tokenHash(token)]);
}

async function userFor(token: string) {
  await schema();
  const { rows } = await pool.query(
    "select u.id, u.email from auth_sessions s join auth_users u on u.id = s.user_id where s.token_hash = $1 and s.expires_at > now()",
    [tokenHash(token)],
  );
  return rows[0] ?? null;
}

export const bearer = (req: Request) => req.get("authorization")?.match(/^Bearer (.+)$/i)?.[1] ?? null;

/** Express middleware: 401 unless the request carries a valid session token. */
export async function requireUser(req: Request, res: Response, next: NextFunction) {
  const token = bearer(req);
  const user = token ? await userFor(token) : null;
  if (!user) {
    res.status(401).json({ error: "sign in required" });
    return;
  }
  res.locals.user = user;
  next();
}
TS
cat > src/app.ts <<'TS'
import express from "express";
import { bearer, requireUser, signIn, signOut, signUp } from "./auth.ts";
import { getUsers } from "./db.ts";

/** Builds the Express app. server.ts listens; tests call createApp() directly. */
export function createApp(): express.Express {
  const app = express();
  app.use(express.json());

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.post("/auth/signup", async (req, res) => {
    const user = await signUp(String(req.body?.email ?? ""), String(req.body?.password ?? ""));
    if (!user) res.status(409).json({ error: "email already registered" });
    else res.status(201).json(user);
  });

  app.post("/auth/login", async (req, res) => {
    const token = await signIn(String(req.body?.email ?? ""), String(req.body?.password ?? ""));
    if (!token) res.status(401).json({ error: "wrong email or password" });
    else res.json({ token });
  });

  app.post("/auth/logout", requireUser, async (req, res) => {
    await signOut(bearer(req) ?? "");
    res.status(204).end();
  });

  app.get("/users", requireUser, async (_req, res) => {
    const users = await getUsers();
    res.json(users.map(({ id, name, email }) => ({ id, name, email })));
  });

  return app;
}
TS
