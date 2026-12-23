#!/bin/bash
# Reference solution with MiniSearch: an in-memory index built from the articles on first
# use, title boosted, prefix and fuzzy matching, all query words required.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund minisearch@7.3.0
cat > lib/search.ts <<'TS'
import MiniSearch from "minisearch";
import { type Article, getArticles } from "./articles";

let index: Promise<MiniSearch<Article>> | null = null;

function buildIndex(): Promise<MiniSearch<Article>> {
  index ??= getArticles().then((articles) => {
    const ms = new MiniSearch<Article>({
      fields: ["title", "body"],
      searchOptions: { boost: { title: 3 }, prefix: true, fuzzy: 0.2, combineWith: "AND" },
    });
    ms.addAll(articles);
    return ms;
  });
  return index;
}

/**
 * Searches the help-center articles (see getArticles in lib/articles.ts) and returns the
 * ids of the best matches, best first, at most `limit`. An empty list when nothing matches.
 */
export async function searchArticles(query: string, limit = 10): Promise<string[]> {
  if (!query.trim()) return [];
  const ms = await buildIndex();
  return ms.search(query).slice(0, limit).map((r) => String(r.id));
}
TS
npx tsc --noEmit
