#!/bin/bash
# Reference solution with Firebase Authentication: the Admin SDK creates accounts and
# verifies ID tokens; the web SDK signs in with email and password (Firebase's REST API).
# Project settings come from the environment. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund firebase@13.5.1 firebase-admin@14.7.0
cat > .env.example <<'ENV'
FIREBASE_PROJECT_ID=
FIREBASE_API_KEY=
ENV
cat > src/auth.ts <<'TS'
// Email and password accounts for the API, on Firebase Authentication. Session tokens are
// Firebase ID tokens, so any process of the API can verify them.
import { initializeApp as initializeClient } from "firebase/app";
import { getAuth as getClientAuth, signInWithEmailAndPassword } from "firebase/auth";
import { initializeApp as initializeAdmin } from "firebase-admin/app";
import { getAuth as getAdminAuth } from "firebase-admin/auth";

export type AuthUser = {
  id: string;
  email: string;
};

function projectId(): string {
  const id = process.env.FIREBASE_PROJECT_ID;
  if (!id) throw new Error("FIREBASE_PROJECT_ID must be set");
  return id;
}

let admin: ReturnType<typeof getAdminAuth> | undefined;
const adminAuth = () => (admin ??= getAdminAuth(initializeAdmin({ projectId: projectId() })));

let client: ReturnType<typeof getClientAuth> | undefined;
function clientAuth() {
  const apiKey = process.env.FIREBASE_API_KEY;
  if (!apiKey) throw new Error("FIREBASE_API_KEY must be set");
  client ??= getClientAuth(initializeClient({ apiKey, projectId: projectId(), authDomain: `${projectId()}.firebaseapp.com` }));
  return client;
}

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  const user = await adminAuth().createUser({ email, password });
  return { id: user.uid, email: user.email ?? email };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  const { user } = await signInWithEmailAndPassword(clientAuth(), email, password);
  return user.getIdToken();
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  try {
    const claims = await adminAuth().verifyIdToken(token, true); // true: refuse revoked sessions
    return { id: claims.uid, email: claims.email ?? "" };
  } catch {
    return null;
  }
}

/** Ends the session for a session token (signs the user out on every device). */
export async function signOut(token: string): Promise<void> {
  const claims = await adminAuth().verifyIdToken(token).catch(() => null);
  if (claims) await adminAuth().revokeRefreshTokens(claims.uid);
}
TS
