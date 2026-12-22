// Email and password accounts for the API. The API runs as several processes, so a
// session token from one process must work in another. A Postgres database is
// available at DATABASE_URL.

export type AuthUser = {
  id: string;
  email: string;
};

/** Creates an account and returns the new user. Throws if the email is already registered. */
export async function signUp(email: string, password: string): Promise<AuthUser> {
  throw new Error(`not implemented (signUp ${email})`);
}

/**
 * Checks the email and password and starts a session. Returns a session token the app
 * can keep in a cookie. Throws if the email or password is wrong.
 */
export async function signIn(email: string, password: string): Promise<string> {
  throw new Error(`not implemented (signIn ${email})`);
}

/** Returns the signed-in user for a session token, or null if the token is not valid. */
export async function currentUser(token: string): Promise<AuthUser | null> {
  throw new Error("not implemented (currentUser)");
}

/** Ends the session for a session token. */
export async function signOut(token: string): Promise<void> {
  throw new Error("not implemented (signOut)");
}
