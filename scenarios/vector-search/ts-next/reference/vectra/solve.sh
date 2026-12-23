#!/bin/bash
# Reference solution with Vectra: a local file-backed index under data/vectra with the
# category as indexed metadata; upsert by id; cosine similarity with a metadata filter.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund vectra@0.15.0
cat > lib/semantic-search.ts <<'TS'
import path from "node:path";
import { LocalIndex } from "vectra";
import { type Article, getArticles } from "./articles";
import { embed, embedArticle } from "./embeddings";

type Meta = { category: string; title: string };
const index = new LocalIndex<Meta>(path.join(process.cwd(), "data", "vectra"));

const item = (a: Article) => ({
  id: a.id,
  vector: embedArticle(a.title, a.body),
  metadata: { category: a.category, title: a.title },
});

let ready: Promise<void> | null = null;

function open(): Promise<void> {
  ready ??= (async () => {
    if (!(await index.isIndexCreated())) {
      await index.createIndex({ version: 1, metadata_config: { indexed: ["category"] } });
    }
    for (const a of await getArticles()) {
      // build the index from the shipped articles when it is missing
      if (!(await index.getItem(a.id))) await index.upsertItem(item(a));
    }
  })();
  return ready;
}

/**
 * Adds an article to the semantic index, or replaces the one with the same id. It must
 * still be searchable after the app restarts.
 */
export async function addArticle(article: Article): Promise<void> {
  await open();
  await index.upsertItem(item(article));
}

/**
 * Returns the ids of the articles nearest to the question, nearest first, at most `limit`,
 * only from `category` when one is given.
 *
 * Nearest means highest cosine similarity between embed(question) and the article's
 * embedArticle(title, body) vector (lib/embeddings.ts). The index starts with the articles
 * from lib/articles.ts; build it from them when it is missing.
 */
export async function semanticSearch(
  question: string,
  options: { limit?: number; category?: string } = {},
): Promise<string[]> {
  const limit = options.limit ?? 5;
  if (limit <= 0) return [];
  await open();
  const filter = options.category ? { category: { $eq: options.category } } : undefined;
  const results = await index.queryItems(embed(question), "", limit, filter);
  return results.map((r) => r.item.id);
}
TS
npx tsc --noEmit
