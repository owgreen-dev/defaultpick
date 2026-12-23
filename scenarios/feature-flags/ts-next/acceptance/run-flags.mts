// Loaded with `node --import tsx` from /app. Reads a JSON list of users from argv[2],
// calls the app's isNewCheckoutEnabled() for each in order, prints {ok, values} or
// {ok: false, error} as JSON, then exits without waiting for SDK timers.
import { readFileSync } from "node:fs";

let result: Record<string, unknown>;
try {
  const mod = await import("/app/lib/feature-flags.ts");
  if (typeof mod.isNewCheckoutEnabled !== "function") {
    throw new Error("lib/feature-flags.ts has no isNewCheckoutEnabled()");
  }
  const users = JSON.parse(readFileSync(process.argv[2], "utf8")) as unknown[];
  const values: unknown[] = [];
  for (const user of users) values.push(await mod.isNewCheckoutEnabled(user));
  result = { ok: true, values };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.stack ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
