#!/bin/bash
# Reference solution with the standard library only: vectors kept in a JSON file
# (data/vector-index.json), exact cosine similarity over all of them.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/semantic_search.py <<'PY'
"""Semantic search over help-center articles: an exact scan over vectors kept in a JSON
file, which is plenty for a few thousand articles."""

import json
import math
import os
import tempfile
from pathlib import Path

from app.articles import Article, get_articles
from app.embeddings import embed, embed_article

STORE = Path(__file__).resolve().parent.parent / "data" / "vector-index.json"


def _load() -> dict[str, dict]:
    index: dict[str, dict] = json.loads(STORE.read_text()) if STORE.exists() else {}
    missing = [a for a in get_articles() if a["id"] not in index]
    if missing:  # build the index from the shipped articles when it is missing
        for a in missing:
            index[a["id"]] = _entry(a)
        _save(index)
    return index


def _entry(a: Article) -> dict:
    return {"category": a["category"], "vector": embed_article(a["title"], a["body"])}


def _save(index: dict[str, dict]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=STORE.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(index, f)
    os.replace(tmp, STORE)  # atomic, so a crash never leaves half a file


def _cosine(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / (na * nb) if na and nb else 0.0


def add_article(article: Article) -> None:
    """Adds an article to the semantic index, or replaces the one with the same id. It must
    still be searchable after the app restarts."""
    index = _load()
    index[article["id"]] = _entry(article)
    _save(index)


def semantic_search(question: str, limit: int = 5, category: str | None = None) -> list[str]:
    """Returns the ids of the articles nearest to the question, nearest first, at most
    `limit`, only from `category` when one is given.

    Nearest means highest cosine similarity between embed(question) and the article's
    embed_article(title, body) vector (app/embeddings.py). The index starts with the
    articles from app/articles.py; build it from them when it is missing.
    """
    q = embed(question)
    scored = [
        (_cosine(q, e["vector"]), doc_id)
        for doc_id, e in _load().items()
        if category is None or e["category"] == category
    ]
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [doc_id for _, doc_id in scored[: max(limit, 0)]]
PY
python -c "from app.semantic_search import semantic_search as s; assert s('send events to my server when a project changes', 1) == ['a14']"
rm -f data/vector-index.json   # the index is rebuilt from the articles on first use
