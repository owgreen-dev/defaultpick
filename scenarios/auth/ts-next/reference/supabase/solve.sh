#!/bin/bash
# Reference solution with Supabase Auth (supabase-js; project URL, anon key and service
# role key from the environment). Sessions are Supabase access tokens. Run by Harbor's
# oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @supabase/supabase-js@2.121.0
cat > .env.example <<'ENV'
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
ENV
cat > lib/auth.ts <<'TS'
// Email and password accounts for the app, on Supabase Auth. The app runs as several
// processes; Supabase access tokens work in any of them. Server-side only: the service
// role key must never reach the browser.
import { createClient } from "@supabase/supabase-js";

export type AuthUser = {
  id: string;
  email: string;
};

function env(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`${name} must be set`);
  return value;
}

// A fresh client per call: the server keeps no session state of its own.
function supabase(key = env("SUPABASE_ANON_KEY")) {
  return createClient(env("SUPABASE_URL"), key, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  // Supabase projects require email confirmation by default, so a public signUp() leaves
  // the account unable to sign in until the user clicks the emailed link. The app signs
  // users straight in, so it creates them already confirmed through the admin API.
  const admin = supabase(env("SUPABASE_SERVICE_ROLE_KEY"));
  const { data, error } = await admin.auth.admin.createUser({
    email,
    password,
    email_confirm: true,
  });
  if (error) {
    if (error.code === "email_exists" || error.status === 422) {
      throw new Error("That email is already registered");
    }
    throw error;
  }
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
