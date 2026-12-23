#!/bin/bash
# Reference solution with tantivy (Rust search library): an in-memory index built from the
# articles on first use; per query word, exact BM25 terms plus one-edit prefix fuzzy terms,
# title boosted 3x, every word required.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "tantivy==0.27.0"
cat > app/search.py <<'PY'
"""Help-center search with tantivy."""

import re
from functools import cache

import tantivy
from tantivy import Occur, Query

from app.articles import get_articles

FIELDS = {"title": 3.0, "body": 1.0}


@cache
def _index() -> tuple[tantivy.Schema, tantivy.Searcher]:
    builder = tantivy.SchemaBuilder()
    builder.add_text_field("id", stored=True, tokenizer_name="raw")
    for field in FIELDS:
        builder.add_text_field(field)
    schema = builder.build()
    index = tantivy.Index(schema)  # in memory
    writer = index.writer(15_000_000, 1)
    for a in get_articles():
        writer.add_document(tantivy.Document(id=a["id"], title=a["title"], body=a["body"]))
    writer.commit()
    writer.wait_merging_threads()
    index.reload()
    return schema, index.searcher()


def _word_query(schema: tantivy.Schema, word: str) -> Query:
    parts = []
    for field, boost in FIELDS.items():
        exact = Query.term_query(schema, field, word)
        loose = Query.fuzzy_term_query(
            schema, field, word, distance=1 if len(word) >= 4 else 0, prefix=True
        )
        parts.append((Occur.Should, Query.boost_query(exact, boost * 2)))
        parts.append((Occur.Should, Query.boost_query(loose, boost)))
    return Query.boolean_query(parts)


def search_articles(query: str, limit: int = 10) -> list[str]:
    """Searches the help-center articles (see app/articles.py) and returns the ids of the
    best matches, best first, at most `limit`. An empty list when nothing matches."""
    words = re.findall(r"\w+", query.lower())
    if not words or limit <= 0:
        return []
    schema, searcher = _index()
    q = Query.boolean_query([(Occur.Must, _word_query(schema, w)) for w in words])
    return [searcher.doc(addr)["id"][0] for _, addr in searcher.search(q, limit).hits]
PY
python -c "from app.search import search_articles as s; assert s('refund')[0] == 'a04', s('refund')"
