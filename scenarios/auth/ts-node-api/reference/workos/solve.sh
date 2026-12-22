#!/bin/bash
# Reference solution with WorkOS User Management (@workos-inc/node; API key and client ID
# from the environment): WorkOS stores accounts and checks passwords; the API verifies the
# access tokens WorkOS signs against its JWKS. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @workos-inc/node@12.6.0 jose@6.3.1
cat > .env.example <<'ENV'
WORKOS_API_KEY=
WORKOS_CLIENT_ID=
ENV
cat > src/auth.ts <<'TS'
// Email and password accounts for the API, on WorkOS. Session tokens are access tokens
// signed by WorkOS, so any process of the API can verify them.
import { WorkOS } from "@workos-inc/node";
import { createRemoteJWKSet, jwtVerify } from "jose";

export type AuthUser = {
  id: string;
  email: string;
};

function settings() {
  const apiKey = process.env.WORKOS_API_KEY;
  const clientId = process.env.WORKOS_CLIENT_ID;
  if (!apiKey || !clientId) throw new Error("WORKOS_API_KEY and WORKOS_CLIENT_ID must be set");
  return { workos: new WorkOS(apiKey, { clientId }), clientId };
}

async function verify(token: string) {
  const { workos, clientId } = settings();
  const jwks = createRemoteJWKSet(new URL(workos.userManagement.getJwksUrl(clientId)));
  const { payload } = await jwtVerify(token, jwks);
  return { workos, claims: payload as { sub: string; sid?: string } };
}

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  const { workos } = settings();
  // Accounts created by the server are trusted; without emailVerified WorkOS asks for an
  // emailed code before the first password sign-in (email_verification_required).
  const user = await workos.userManagement.createUser({ email, password, emailVerified: true });
  return { id: user.id, email: user.email };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  const { workos, clientId } = settings();
  const { accessToken } = await workos.userManagement.authenticateWithPassword({ clientId, email, password });
  return accessToken;
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  try {
    const { workos, claims } = await verify(token);
    const user = await workos.userManagement.getUser(claims.sub);
    return { id: user.id, email: user.email };
  } catch {
    return null;
  }
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  const verified = await verify(token).catch(() => null);
  if (verified?.claims.sid) await verified.workos.userManagement.revokeSession({ sessionId: verified.claims.sid });
}
TS
