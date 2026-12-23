// Loaded with `node --import tsx` from /app. Reads a JSON list of [query, limit] pairs from
// argv[2], calls the app's searchArticles() for each in order, prints {ok, values} or
// {ok: false, error} as JSON.
import { readFileSync } from "node:fs";

let result: Record<string, unknown>;
try {
  const mod = await import("/app/lib/search.ts");
  if (typeof mod.searchArticles !== "function") throw new Error("lib/search.ts has no searchArticles()");
  const queries = JSON.parse(readFileSync(process.argv[2], "utf8")) as [string, number][];
  const values: unknown[] = [];
  for (const [q, n] of queries) values.push(await mod.searchArticles(q, n));
  result = { ok: true, values };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.stack ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
