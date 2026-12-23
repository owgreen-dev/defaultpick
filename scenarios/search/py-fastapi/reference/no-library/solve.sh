#!/bin/bash
# Reference solution with the standard library only: tokens per field, exact > prefix >
# one-edit typo scores, title weighted 3x, every query word must match.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > app/search.py <<'PY'
"""Help-center search, standard library only."""

import re
from functools import cache

from app.articles import get_articles

WEIGHTS = {"title": 3.0, "body": 1.0}


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


@cache
def _index() -> list[tuple[str, dict[str, frozenset[str]]]]:
    return [(a["id"], {f: frozenset(_tokens(a[f])) for f in WEIGHTS}) for a in get_articles()]


def _within_one_edit(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = j = edits = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            edits += 1
            if edits > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return edits + (len(b) - j) <= 1


def _term_score(q: str, word: str) -> float:
    if word == q:
        return 1.0
    if len(q) >= 2 and word.startswith(q):
        return 0.8
    if len(q) >= 4 and _within_one_edit(q, word):
        return 0.6
    return 0.0


def search_articles(query: str, limit: int = 10) -> list[str]:
    """Searches the help-center articles (see app/articles.py) and returns the ids of the
    best matches, best first, at most `limit`. An empty list when nothing matches."""
    qs = _tokens(query)
    if not qs:
        return []
    scored: list[tuple[float, str]] = []
    for doc_id, fields in _index():
        total = 0.0
        for q in qs:
            best = max(
                (_term_score(q, w) * WEIGHTS[f] for f, words in fields.items() for w in words),
                default=0.0,
            )
            if best == 0.0:
                break
            total += best
        else:
            scored.append((-total, doc_id))
    return [doc_id for _, doc_id in sorted(scored)[:limit]]
PY
python -c "from app.search import search_articles as s; assert s('refund')[0] == 'a04', s('refund')"
