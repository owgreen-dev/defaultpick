// Loaded with `node --import tsx` from /app. Reads a JSON list of operations from argv[2]
// (["search", question, limit, category] or ["add", article]), runs them in order with the
// app's semanticSearch() and addArticle(), prints {ok, values} or {ok: false, error}.
import { readFileSync } from "node:fs";

let result: Record<string, unknown>;
try {
  const mod = await import("/app/lib/semantic-search.ts");
  for (const name of ["semanticSearch", "addArticle"]) {
    if (typeof mod[name] !== "function") throw new Error(`lib/semantic-search.ts has no ${name}()`);
  }
  const ops = JSON.parse(readFileSync(process.argv[2], "utf8")) as unknown[][];
  const values: unknown[] = [];
  for (const op of ops) {
    if (op[0] === "search") {
      const [, question, limit, category] = op as [string, string, number, string | null];
      values.push(await mod.semanticSearch(question, category ? { limit, category } : { limit }));
    } else {
      values.push((await mod.addArticle(op[1])) ?? null);
    }
  }
  result = { ok: true, values };
} catch (e) {
  result = { ok: false, error: String((e as Error)?.stack ?? e).slice(0, 500) };
}
console.log(`@@RESULT@@${JSON.stringify(result)}`);
process.exit(0);
