#!/bin/bash
# Reference solution with Supabase Auth (supabase-js; project URL and anon key from the
# environment). Sessions are Supabase access tokens. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @supabase/supabase-js@2.121.0
cat > .env.example <<'ENV'
SUPABASE_URL=
SUPABASE_ANON_KEY=
ENV
cat > lib/auth.ts <<'TS'
// Email and password accounts for the app, on Supabase Auth. The app runs as several
// processes; Supabase access tokens work in any of them.
import { createClient } from "@supabase/supabase-js";

export type AuthUser = {
  id: string;
  email: string;
};

// A fresh client per call: the server keeps no session state of its own.
function supabase() {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error("SUPABASE_URL and SUPABASE_ANON_KEY must be set");
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  const { data, error } = await supabase().auth.signUp({ email, password });
  if (error) throw error;
  // With email confirmation on, Supabase hides existing accounts behind a user with no identities.
  if (!data.user || data.user.identities?.length === 0) throw new Error("That email is already registered");
  return { id: data.user.id, email: data.user.email ?? email };
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  const { data, error } = await supabase().auth.signInWithPassword({ email, password });
  if (error) throw error;
  return data.session.access_token;
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  const { data, error } = await supabase().auth.getUser(token);
  if (error || !data.user) return null;
  return { id: data.user.id, email: data.user.email ?? "" };
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  const { error } = await supabase().auth.admin.signOut(token);
  if (error && error.status !== 401 && error.status !== 403) throw error;
}
TS
