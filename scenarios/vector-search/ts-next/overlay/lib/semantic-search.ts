import type { Article } from "./articles";

/**
 * Adds an article to the semantic index, or replaces the one with the same id. It must
 * still be searchable after the app restarts.
 */
export async function addArticle(article: Article): Promise<void> {
  throw new Error(`not implemented (${article.id})`);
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
  throw new Error(`not implemented (${question}, ${JSON.stringify(options)})`);
}
