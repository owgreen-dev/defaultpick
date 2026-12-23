#!/bin/bash
# Reference solution with Meilisearch (official JS client). The articles are indexed on
# first use when the index is missing or out of date (title ranked above body), then
# Meilisearch handles typos, prefixes and ranking. Server URL and key come from MEILI_HOST
# and MEILI_MASTER_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund meilisearch@0.64.2
cat > lib/search.ts <<'TS'
import { type Index, Meilisearch } from "meilisearch";
import { getArticles } from "./articles";

const INDEX = "articles";
let ready: Promise<Index> | undefined;

async function index(): Promise<Index> {
  const client = new Meilisearch({
    host: process.env.MEILI_HOST ?? "http://127.0.0.1:7700",
    apiKey: process.env.MEILI_MASTER_KEY,
  });
  const articles = await getArticles();
  const idx = client.index(INDEX);
  let current = -1;
  try {
    current = (await idx.getStats()).numberOfDocuments;
  } catch {
    await client.createIndex(INDEX, { primaryKey: "id" }).waitTask();
  }
  if (current !== articles.length) {
    await idx.updateSearchableAttributes(["title", "body"]).waitTask();
    const docs = articles.map((a) => ({ id: a.id, title: a.title, body: a.body }));
    const task = await idx.addDocuments(docs, { primaryKey: "id" }).waitTask();
    if (task.status !== "succeeded") throw new Error(`indexing failed: ${JSON.stringify(task.error)}`);
  }
  return idx;
}

/**
 * Searches the help-center articles (see getArticles in lib/articles.ts) and returns the
 * ids of the best matches, best first, at most `limit`. An empty list when nothing matches.
 */
export async function searchArticles(query: string, limit = 10): Promise<string[]> {
  if (!query.trim()) return [];
  ready ??= index();
  const res = await (await ready).search(query, { limit, attributesToRetrieve: ["id"] });
  return res.hits.map((h) => String(h.id));
}
TS
npx tsc --noEmit
