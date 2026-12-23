#!/bin/bash
# Reference solution with Orama: an in-memory database built from the articles on first
# use, title boosted, typo tolerance 1, all query words required (threshold 0).
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @orama/orama@3.1.18
cat > lib/search.ts <<'TS'
import { create, insertMultiple, search } from "@orama/orama";
import { getArticles } from "./articles";

const schema = { id: "string", title: "string", body: "string" } as const;

async function buildDb() {
  const db = create({ schema });
  await insertMultiple(db, await getArticles());
  return db;
}

let db: ReturnType<typeof buildDb> | null = null;

/**
 * Searches the help-center articles (see getArticles in lib/articles.ts) and returns the
 * ids of the best matches, best first, at most `limit`. An empty list when nothing matches.
 */
export async function searchArticles(query: string, limit = 10): Promise<string[]> {
  if (!query.trim()) return [];
  db ??= buildDb();
  const result = await search(await db, {
    term: query,
    properties: ["title", "body"],
    boost: { title: 3 },
    tolerance: 1,
    threshold: 0,
    limit,
  });
  return result.hits.map((h) => h.document.id);
}
TS
npx tsc --noEmit
