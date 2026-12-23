import { readFile } from "node:fs/promises";
import path from "node:path";

export type Article = {
  id: string;
  title: string;
  body: string;
  category: string; // billing, account, security, team, developer, data, integrations, general
};

/** Returns the help-center articles shipped with the app (data/articles.json). */
export async function getArticles(): Promise<Article[]> {
  const raw = await readFile(path.join(process.cwd(), "data", "articles.json"), "utf8");
  return JSON.parse(raw) as Article[];
}
