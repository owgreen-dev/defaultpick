#!/bin/bash
# Reference solution without an auth library: scrypt password hashes (node:crypto) and
# random session tokens, stored hashed in Postgres through the pg driver. Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > src/auth.ts <<'TS'
// Email and password accounts for the API. The API runs as several processes, so a
// session token from one process must work in another. A Postgres database is
// available at DATABASE_URL.
import { createHash, randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import pg from "pg";

export type AuthUser = {
  id: string;
  email: string;
};

const scryptAsync = promisify(scrypt) as (pw: string, salt: Buffer, len: number) => Promise<Buffer>;
const SESSION_DAYS = 30;
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
let ready: Promise<unknown> | undefined;

function schema() {
  ready ??= pool.query(`
    create table if not exists auth_users (
      id uuid primary key default gen_random_uuid(),
      email text not null unique,
      password_hash text not null,
      created_at timestamptz not null default now()
    );
    create table if not exists auth_sessions (
      token_hash text primary key,
      user_id uuid not null references auth_users(id) on delete cascade,
      expires_at timestamptz not null
    );`);
  return ready;
}

async function hashPassword(password: string): Promise<string> {
  const salt = randomBytes(16);
  const key = await scryptAsync(password, salt, 64);
  return `scrypt$${salt.toString("base64")}$${key.toString("base64")}`;
}

async function checkPassword(password: string, stored: string): Promise<boolean> {
  const [, salt, key] = stored.split("$");
  const want = Buffer.from(key, "base64");
  const got = await scryptAsync(password, Buffer.from(salt, "base64"), want.length);
  return timingSafeEqual(got, want);
}

const tokenHash = (token: string) => createHash("sha256").update(token).digest("hex");
const normal = (email: string) => email.trim().toLowerCase();

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  await schema();
  const { rows } = await pool.query(
    "insert into auth_users (email, password_hash) values ($1, $2) on conflict (email) do nothing returning id, email",
    [normal(email), await hashPassword(password)],
  );
  if (rows.length === 0) throw new Error("That email is already registered");
  return { id: rows[0].id, email: rows[0].email };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  await schema();
  const { rows } = await pool.query("select id, password_hash from auth_users where email = $1", [normal(email)]);
  if (rows.length === 0 || !(await checkPassword(password, rows[0].password_hash))) {
    throw new Error("Wrong email or password");
  }
  const token = randomBytes(32).toString("base64url");
  await pool.query(
    `insert into auth_sessions (token_hash, user_id, expires_at) values ($1, $2, now() + interval '${SESSION_DAYS} days')`,
    [tokenHash(token), rows[0].id],
  );
  return token;
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  await schema();
  const { rows } = await pool.query(
    `select u.id, u.email from auth_sessions s join auth_users u on u.id = s.user_id
     where s.token_hash = $1 and s.expires_at > now()`,
    [tokenHash(token)],
  );
  return rows.length ? { id: rows[0].id, email: rows[0].email } : null;
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  await schema();
  await pool.query("delete from auth_sessions where token_hash = $1", [tokenHash(token)]);
}
TS
