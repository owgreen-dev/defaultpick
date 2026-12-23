#!/bin/bash
# Reference solution with LanceDB: a table under data/lancedb with id, category and a
# 256-float vector; merge-insert upserts by id; cosine distance with a category filter.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
npm install --no-audit --no-fund @lancedb/lancedb@0.42.1 apache-arrow@21.2.0
cat > lib/semantic-search.ts <<'TS'
import path from "node:path";
import * as lancedb from "@lancedb/lancedb";
import { Field, FixedSizeList, Float32, Schema, Utf8 } from "apache-arrow";
import { type Article, getArticles } from "./articles";
import { DIM, embed, embedArticle } from "./embeddings";

const STORE = path.join(process.cwd(), "data", "lancedb");
const schema = new Schema([
  new Field("id", new Utf8()),
  new Field("title", new Utf8()),
  new Field("category", new Utf8()),
  new Field("vector", new FixedSizeList(DIM, new Field("item", new Float32(), true))),
]);

type Row = { id: string; title: string; category: string; vector: number[] };
const row = (a: Article): Row => ({
  id: a.id,
  title: a.title,
  category: a.category,
  vector: embedArticle(a.title, a.body),
});

let table: Promise<lancedb.Table> | null = null;

function openTable(): Promise<lancedb.Table> {
  table ??= (async () => {
    const db = await lancedb.connect(STORE);
    const t = await db.createEmptyTable("articles", schema, { existOk: true });
    const have = new Set((await t.query().select(["id"]).toArray()).map((r) => String(r.id)));
    const missing = (await getArticles()).filter((a) => !have.has(a.id)).map(row);
    if (missing.length) await t.add(missing); // build the index from the shipped articles
    return t;
  })();
  return table;
}

/**
 * Adds an article to the semantic index, or replaces the one with the same id. It must
 * still be searchable after the app restarts.
 */
export async function addArticle(article: Article): Promise<void> {
  const t = await openTable();
  await t.mergeInsert("id").whenMatchedUpdateAll().whenNotMatchedInsertAll().execute([row(article)]);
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
  let query = (await openTable()).vectorSearch(embed(question)).distanceType("cosine").limit(limit);
  if (options.category) query = query.where(`category = '${options.category.replaceAll("'", "''")}'`);
  return (await query.toArray()).map((r) => String(r.id));
}
TS
npx tsc --noEmit
