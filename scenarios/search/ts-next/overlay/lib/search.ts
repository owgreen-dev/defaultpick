/**
 * Searches the help-center articles (see getArticles in lib/articles.ts) and returns the
 * ids of the best matches, best first, at most `limit`. An empty list when nothing matches.
 */
export async function searchArticles(query: string, limit = 10): Promise<string[]> {
  throw new Error(`not implemented (${query}, ${limit})`);
}
