// Loaded with `node --import tsx` from /app. Runs one auth call in its own process
// (signUp | signIn | currentUser | signOut, with string arguments), prints
// {ok, value} or {ok: false, error} as JSON, then exits even if a pool is still open.
const auth = await import("/app/lib/auth.ts");
const [op, ...args] = process.argv.slice(2);
const fns: Record<string, (...a: string[]) => Promise<unknown>> = {
  signUp: auth.signUp,
  signIn: auth.signIn,
  currentUser: auth.currentUser,
  signOut: auth.signOut,
};
let result: unknown;
try {
  const fn = fns[op];
  if (typeof fn !== "function") throw new Error(`lib/auth.ts has no ${op}()`);
  result = { ok: true, value: (await fn(...args)) ?? null };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.message ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
