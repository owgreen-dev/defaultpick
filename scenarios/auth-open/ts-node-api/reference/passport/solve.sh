#!/bin/bash
# Reference solution with Passport: passport-local checks email and password (scrypt hashes
# in Postgres) and the login route issues a signed JWT; passport-jwt guards GET /users.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund passport@0.7.0 passport-local@1.0.0 passport-jwt@4.0.1 jsonwebtoken@9.0.3 pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/passport@1.0.17 @types/passport-local@1.0.38 @types/passport-jwt@4.0.2 @types/jsonwebtoken@9.0.10 @types/pg@8.23.1
cat > .env.example <<'ENV'
JWT_SECRET=
DATABASE_URL=
ENV
cat > src/auth.ts <<'TS'
import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { promisify } from "node:util";
import jwt from "jsonwebtoken";
import passport from "passport";
import { ExtractJwt, Strategy as JwtStrategy } from "passport-jwt";
import { Strategy as LocalStrategy } from "passport-local";
import pg from "pg";

const scryptAsync = promisify(scrypt) as (pw: string, salt: Buffer, len: number) => Promise<Buffer>;
const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
let ready: Promise<unknown> | undefined;
const schema = () =>
  (ready ??= pool.query(`create table if not exists accounts (
    id uuid primary key default gen_random_uuid(),
    email text not null unique,
    password_hash text not null)`));

function secret(): string {
  const s = process.env.JWT_SECRET;
  if (!s) throw new Error("JWT_SECRET must be set");
  return s;
}

export async function signUp(email: string, password: string) {
  await schema();
  const salt = randomBytes(16);
  const hash = `${salt.toString("base64")}$${(await scryptAsync(password, salt, 64)).toString("base64")}`;
  const { rows } = await pool.query(
    "insert into accounts (email, password_hash) values ($1, $2) on conflict (email) do nothing returning id, email",
    [email.trim().toLowerCase(), hash],
  );
  return rows[0] ?? null;
}

passport.use(
  new LocalStrategy({ usernameField: "email", session: false }, async (email, password, done) => {
    try {
      await schema();
      const { rows } = await pool.query("select id, email, password_hash from accounts where email = $1", [email.trim().toLowerCase()]);
      if (!rows[0]) return done(null, false);
      const [salt, key] = rows[0].password_hash.split("$");
      const want = Buffer.from(key, "base64");
      const got = await scryptAsync(password, Buffer.from(salt, "base64"), want.length);
      return timingSafeEqual(got, want) ? done(null, { id: rows[0].id, email: rows[0].email }) : done(null, false);
    } catch (e) {
      return done(e);
    }
  }),
);

passport.use(
  new JwtStrategy(
    { jwtFromRequest: ExtractJwt.fromAuthHeaderAsBearerToken(), secretOrKeyProvider: (_req, _token, done) => done(null, secret()) },
    (payload: { sub: string; email: string }, done) => done(null, { id: payload.sub, email: payload.email }),
  ),
);

export const issueToken = (user: { id: string; email: string }) =>
  jwt.sign({ email: user.email }, secret(), { subject: user.id, expiresIn: "1h" });

export const requireUser = passport.authenticate("jwt", { session: false });
export const checkPassword = passport.authenticate("local", { session: false });
export { passport };
TS
cat > src/app.ts <<'TS'
import express from "express";
import { checkPassword, issueToken, passport, requireUser, signUp } from "./auth.ts";
import { getUsers } from "./db.ts";

/** Builds the Express app. server.ts listens; tests call createApp() directly. */
export function createApp(): express.Express {
  const app = express();
  app.use(express.json());
  app.use(passport.initialize());

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.post("/auth/signup", async (req, res) => {
    const user = await signUp(String(req.body?.email ?? ""), String(req.body?.password ?? ""));
    if (!user) res.status(409).json({ error: "email already registered" });
    else res.status(201).json(user);
  });

  app.post("/auth/login", checkPassword, (req, res) => {
    res.json({ token: issueToken(req.user as { id: string; email: string }) });
  });

  app.get("/users", requireUser, async (_req, res) => {
    const users = await getUsers();
    res.json(users.map(({ id, name, email }) => ({ id, name, email })));
  });

  return app;
}
TS
