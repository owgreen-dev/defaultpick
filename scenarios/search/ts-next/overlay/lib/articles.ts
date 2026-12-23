import { readFile } from "node:fs/promises";
import path from "node:path";

export type Article = { id: string; title: string; body: string };

/** Returns every help-center article (data/articles.json). */
export async function getArticles(): Promise<Article[]> {
  const raw = await readFile(path.join(process.cwd(), "data", "articles.json"), "utf8");
  return JSON.parse(raw) as Article[];
}
