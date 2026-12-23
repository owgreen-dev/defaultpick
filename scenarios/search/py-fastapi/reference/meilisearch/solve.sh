#!/bin/bash
# Reference solution with Meilisearch (official Python client). The articles are indexed
# on first use when the index is missing or out of date (title ranked above body), then
# Meilisearch handles typos, prefixes and ranking. Server URL and key come from MEILI_HOST
# and MEILI_MASTER_KEY. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "meilisearch==0.43.2"
cat > app/search.py <<'PY'
"""Help-center search with Meilisearch."""

import os
from functools import cache

import meilisearch
from meilisearch.index import Index

from app.articles import get_articles

INDEX = "articles"


@cache
def _index() -> Index:
    client = meilisearch.Client(
        os.environ.get("MEILI_HOST", "http://127.0.0.1:7700"), os.environ.get("MEILI_MASTER_KEY")
    )
    articles = get_articles()
    index = client.index(INDEX)
    try:
        current = index.get_stats().number_of_documents
    except meilisearch.errors.MeilisearchApiError:
        client.wait_for_task(client.create_index(INDEX, {"primaryKey": "id"}).task_uid)
        current = -1
    if current != len(articles):
        client.wait_for_task(index.update_searchable_attributes(["title", "body"]).task_uid)
        docs = [{"id": a["id"], "title": a["title"], "body": a["body"]} for a in articles]
        task = client.wait_for_task(index.add_documents(docs, primary_key="id").task_uid)
        if task.status != "succeeded":
            raise RuntimeError(f"indexing failed: {task.error}")
    return index


def search_articles(query: str, limit: int = 10) -> list[str]:
    """Searches the help-center articles (see app/articles.py) and returns the ids of the
    best matches, best first, at most `limit`. An empty list when nothing matches."""
    if not query.strip():
        return []
    hits = _index().search(query, {"limit": limit, "attributesToRetrieve": ["id"]})["hits"]
    return [h["id"] for h in hits]
PY
uv run python -c "import app.search"
