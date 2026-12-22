#!/bin/bash
# Reference solution with Better Auth (email and password, Postgres through pg, bearer
# plugin so session tokens work outside cookies; tables created by Better Auth's own
# migrator on first use). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund better-auth@1.7.31 pg@8.23.1
npm install --no-audit --no-fund --save-dev @types/pg@8.23.1
cat > .env.example <<'ENV'
BETTER_AUTH_SECRET=
BETTER_AUTH_URL=http://localhost:3000
DATABASE_URL=
ENV
cat > src/better-auth.ts <<'TS'
import { betterAuth, type BetterAuthOptions } from "better-auth";
import { getMigrations } from "better-auth/db/migration";
import { bearer } from "better-auth/plugins";
import pg from "pg";

export const authOptions = {
  database: new pg.Pool({ connectionString: process.env.DATABASE_URL }),
  emailAndPassword: { enabled: true },
  plugins: [bearer()],
} satisfies BetterAuthOptions;

export const auth = betterAuth(authOptions);

let migrated: Promise<void> | undefined;
/** Creates Better Auth's tables if they are missing (safe to run on every start). */
export function ensureSchema(): Promise<void> {
  migrated ??= getMigrations(authOptions).then((m) => m.runMigrations());
  return migrated;
}
TS
cat > src/auth.ts <<'TS'
// Email and password accounts for the API, on Better Auth. Sessions live in Postgres,
// so a session token from one process works in another.
import { auth, ensureSchema } from "./better-auth.ts";

export type AuthUser = {
  id: string;
  email: string;
};

const bearer = (token: string) => new Headers({ authorization: `Bearer ${token}` });

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  await ensureSchema();
  const { user } = await auth.api.signUpEmail({ body: { email, password, name: email.split("@")[0] } });
  return { id: user.id, email: user.email };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  await ensureSchema();
  const { token } = await auth.api.signInEmail({ body: { email, password } });
  return token;
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  await ensureSchema();
  const session = await auth.api.getSession({ headers: bearer(token) });
  return session ? { id: session.user.id, email: session.user.email } : null;
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  await ensureSchema();
  await auth.api.signOut({ headers: bearer(token) });
}
TS
