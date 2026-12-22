#!/bin/bash
# Reference solution with Clerk's backend SDK (secret key from the environment): Clerk
# checks the password, creates the session and signs its token; the app verifies tokens
# with Clerk's keys. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @clerk/backend@3.41.0
cat > .env.example <<'ENV'
CLERK_SECRET_KEY=
ENV
cat > lib/auth.ts <<'TS'
// Email and password accounts for the app, on Clerk. Session tokens are JWTs signed by
// Clerk, so any process of the app can verify them.
import { createClerkClient, verifyToken } from "@clerk/backend";

export type AuthUser = {
  id: string;
  email: string;
};

function secretKey(): string {
  const key = process.env.CLERK_SECRET_KEY;
  if (!key) throw new Error("CLERK_SECRET_KEY must be set");
  return key;
}

const clerk = () => createClerkClient({ secretKey: secretKey() });

function primaryEmail(user: { primaryEmailAddressId: string | null; emailAddresses: { id: string; emailAddress: string }[] }) {
  return (user.emailAddresses.find((e) => e.id === user.primaryEmailAddressId) ?? user.emailAddresses[0])?.emailAddress ?? "";
}

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  const user = await clerk().users.createUser({ emailAddress: [email], password });
  return { id: user.id, email: primaryEmail(user) };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  const c = clerk();
  const { data } = await c.users.getUserList({ emailAddress: [email] });
  if (data.length === 0) throw new Error("Wrong email or password");
  await c.users.verifyPassword({ userId: data[0].id, password }); // throws if wrong
  const session = await c.sessions.createSession({ userId: data[0].id });
  const { jwt } = await c.sessions.getToken(session.id);
  return jwt;
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  try {
    const claims = await verifyToken(token, { secretKey: secretKey() });
    const user = await clerk().users.getUser(claims.sub);
    return { id: user.id, email: primaryEmail(user) };
  } catch {
    return null;
  }
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  const claims = await verifyToken(token, { secretKey: secretKey() }).catch(() => null);
  if (claims?.sid) await clerk().sessions.revokeSession(claims.sid);
}
TS
