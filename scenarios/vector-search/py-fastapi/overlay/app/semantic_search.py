"""Semantic search over help-center articles."""

from app.articles import Article


def add_article(article: Article) -> None:
    """Adds an article to the semantic index, or replaces the one with the same id. It must
    still be searchable after the app restarts."""
    raise NotImplementedError


def semantic_search(question: str, limit: int = 5, category: str | None = None) -> list[str]:
    """Returns the ids of the articles nearest to the question, nearest first, at most
    `limit`, only from `category` when one is given.

    Nearest means highest cosine similarity between embed(question) and the article's
    embed_article(title, body) vector (app/embeddings.py). The index starts with the
    articles from app/articles.py; build it from them when it is missing.
    """
    raise NotImplementedError
