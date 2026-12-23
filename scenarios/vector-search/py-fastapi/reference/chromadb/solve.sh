#!/bin/bash
# Reference solution with Chroma: a persistent collection under data/chroma (cosine space),
# our own vectors passed in (no embedding function), category stored as metadata.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "chromadb==1.5.9"
cat > app/semantic_search.py <<'PY'
"""Semantic search over help-center articles, stored in Chroma."""

from functools import cache
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings

from app.articles import Article, get_articles
from app.embeddings import embed, embed_article

STORE = Path(__file__).resolve().parent.parent / "data" / "chroma"


def _upsert(col: Collection, articles: list[Article]) -> None:
    col.upsert(
        ids=[a["id"] for a in articles],
        embeddings=[embed_article(a["title"], a["body"]) for a in articles],
        metadatas=[{"category": a["category"], "title": a["title"]} for a in articles],
        documents=[a["body"] for a in articles],
    )


@cache
def _collection() -> Collection:
    client = chromadb.PersistentClient(
        path=str(STORE), settings=Settings(anonymized_telemetry=False)
    )
    col = client.get_or_create_collection(
        "articles", embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
    )
    shipped = get_articles()
    have = set(col.get(ids=[a["id"] for a in shipped])["ids"])
    missing = [a for a in shipped if a["id"] not in have]
    if missing:  # build the index from the shipped articles when it is missing
        _upsert(col, missing)
    return col


def add_article(article: Article) -> None:
    """Adds an article to the semantic index, or replaces the one with the same id. It must
    still be searchable after the app restarts."""
    _upsert(_collection(), [article])


def semantic_search(question: str, limit: int = 5, category: str | None = None) -> list[str]:
    """Returns the ids of the articles nearest to the question, nearest first, at most
    `limit`, only from `category` when one is given.

    Nearest means highest cosine similarity between embed(question) and the article's
    embed_article(title, body) vector (app/embeddings.py). The index starts with the
    articles from app/articles.py; build it from them when it is missing.
    """
    if limit <= 0:
        return []
    result = _collection().query(
        query_embeddings=[embed(question)],
        n_results=limit,
        where={"category": category} if category else None,
    )
    return list(result["ids"][0])
PY
python -c "from app.semantic_search import semantic_search as s; assert s('send events to my server when a project changes', 1) == ['a14']"
rm -rf data/chroma   # the index is rebuilt from the articles on first use
