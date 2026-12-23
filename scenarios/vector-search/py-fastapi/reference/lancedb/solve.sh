#!/bin/bash
# Reference solution with LanceDB: a table under data/lancedb with id, category and a
# 256-float vector; merge-insert upserts by id; cosine distance with a category prefilter.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "lancedb==0.42.1"
cat > app/semantic_search.py <<'PY'
"""Semantic search over help-center articles, stored in LanceDB."""

from functools import cache
from pathlib import Path

import lancedb
import pyarrow as pa
from lancedb.table import Table

from app.articles import Article, get_articles
from app.embeddings import DIM, embed, embed_article

STORE = Path(__file__).resolve().parent.parent / "data" / "lancedb"
SCHEMA = pa.schema(
    [
        ("id", pa.string()),
        ("title", pa.string()),
        ("category", pa.string()),
        ("vector", pa.list_(pa.float32(), DIM)),
    ]
)


def _row(a: Article) -> dict:
    return {
        "id": a["id"],
        "title": a["title"],
        "category": a["category"],
        "vector": embed_article(a["title"], a["body"]),
    }


@cache
def _table() -> Table:
    table = lancedb.connect(STORE).create_table("articles", schema=SCHEMA, exist_ok=True)
    have = set(table.to_arrow().column("id").to_pylist())
    missing = [_row(a) for a in get_articles() if a["id"] not in have]
    if missing:  # build the index from the shipped articles when it is missing
        table.add(missing)
    return table


def add_article(article: Article) -> None:
    """Adds an article to the semantic index, or replaces the one with the same id. It must
    still be searchable after the app restarts."""
    (
        _table()
        .merge_insert("id")
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute([_row(article)])
    )


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def semantic_search(question: str, limit: int = 5, category: str | None = None) -> list[str]:
    """Returns the ids of the articles nearest to the question, nearest first, at most
    `limit`, only from `category` when one is given.

    Nearest means highest cosine similarity between embed(question) and the article's
    embed_article(title, body) vector (app/embeddings.py). The index starts with the
    articles from app/articles.py; build it from them when it is missing.
    """
    if limit <= 0:
        return []
    query = _table().search(embed(question)).distance_type("cosine").limit(limit)
    if category:
        query = query.where(f"category = {_quote(category)}", prefilter=True)
    return query.to_arrow().column("id").to_pylist()
PY
python -c "from app.semantic_search import semantic_search as s; assert s('send events to my server when a project changes', 1) == ['a14']"
rm -rf data/lancedb   # the index is rebuilt from the articles on first use
