#!/bin/bash
# Reference solution without a library: vectors kept in a JSON file
# (data/vector-index.json), exact cosine similarity over all of them.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > lib/semantic-search.ts <<'TS'
import { mkdir, readFile, rename, writeFile } from "node:fs/promises";
import path from "node:path";
import { type Article, getArticles } from "./articles";
import { embed, embedArticle } from "./embeddings";

const STORE = path.join(process.cwd(), "data", "vector-index.json");
type Entry = { category: string; vector: number[] };
type Index = Record<string, Entry>;

const entry = (a: Article): Entry => ({ category: a.category, vector: embedArticle(a.title, a.body) });

async function save(index: Index): Promise<void> {
  await mkdir(path.dirname(STORE), { recursive: true });
  const tmp = `${STORE}.${process.pid}.tmp`;
  await writeFile(tmp, JSON.stringify(index));
  await rename(tmp, STORE); // atomic, so a crash never leaves half a file
}

async function load(): Promise<Index> {
  let index: Index = {};
  try {
    index = JSON.parse(await readFile(STORE, "utf8")) as Index;
  } catch {
    // no index yet
  }
  const missing = (await getArticles()).filter((a) => !(a.id in index));
  if (missing.length) {
    // build the index from the shipped articles when it is missing
    for (const a of missing) index[a.id] = entry(a);
    await save(index);
  }
  return index;
}

function cosine(a: number[], b: number[]): number {
  let dot = 0;
  let na = 0;
  let nb = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    na += a[i] * a[i];
    nb += b[i] * b[i];
  }
  return na && nb ? dot / Math.sqrt(na * nb) : 0;
}

/**
 * Adds an article to the semantic index, or replaces the one with the same id. It must
 * still be searchable after the app restarts.
 */
export async function addArticle(article: Article): Promise<void> {
  const index = await load();
  index[article.id] = entry(article);
  await save(index);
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
  const limit = Math.max(options.limit ?? 5, 0);
  const q = embed(question);
  return Object.entries(await load())
    .filter(([, e]) => !options.category || e.category === options.category)
    .map(([id, e]) => ({ id, score: cosine(q, e.vector) }))
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id))
    .slice(0, limit)
    .map((s) => s.id);
}
TS
npx tsc --noEmit
