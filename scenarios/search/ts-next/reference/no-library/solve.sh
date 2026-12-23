#!/bin/bash
# Reference solution without a library: tokens per field, exact > prefix > one-edit typo
# scores, title weighted 3x, every query word must match.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > lib/search.ts <<'TS'
import { getArticles } from "./articles";

const WEIGHTS = { title: 3, body: 1 } as const;
type Field = keyof typeof WEIGHTS;
type Entry = { id: string; words: Record<Field, string[]> };

const tokens = (text: string): string[] => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? [];

function withinOneEdit(a: string, b: string): boolean {
  if (Math.abs(a.length - b.length) > 1) return false;
  if (a.length > b.length) [a, b] = [b, a];
  let i = 0;
  let j = 0;
  let edits = 0;
  while (i < a.length && j < b.length) {
    if (a[i] !== b[j]) {
      if (++edits > 1) return false;
      if (a.length === b.length) i++;
      j++;
    } else {
      i++;
      j++;
    }
  }
  return edits + (b.length - j) <= 1;
}

function termScore(q: string, word: string): number {
  if (word === q) return 1;
  if (q.length >= 2 && word.startsWith(q)) return 0.8;
  if (q.length >= 4 && withinOneEdit(q, word)) return 0.6;
  return 0;
}

let index: Promise<Entry[]> | null = null;

/**
 * Searches the help-center articles (see getArticles in lib/articles.ts) and returns the
 * ids of the best matches, best first, at most `limit`. An empty list when nothing matches.
 */
export async function searchArticles(query: string, limit = 10): Promise<string[]> {
  const qs = tokens(query);
  if (qs.length === 0) return [];
  index ??= getArticles().then((articles) =>
    articles.map((a) => ({ id: a.id, words: { title: tokens(a.title), body: tokens(a.body) } })),
  );
  const scored: { id: string; score: number }[] = [];
  for (const entry of await index) {
    let total = 0;
    let all = true;
    for (const q of qs) {
      let best = 0;
      for (const field of Object.keys(WEIGHTS) as Field[]) {
        for (const w of entry.words[field]) best = Math.max(best, termScore(q, w) * WEIGHTS[field]);
      }
      if (best === 0) {
        all = false;
        break;
      }
      total += best;
    }
    if (all) scored.push({ id: entry.id, score: total });
  }
  scored.sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
  return scored.slice(0, limit).map((s) => s.id);
}
TS
npx tsc --noEmit
