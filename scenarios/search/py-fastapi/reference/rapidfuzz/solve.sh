#!/bin/bash
# Reference solution with RapidFuzz for typo matching: tokens per field, exact > prefix >
# Levenshtein distance 1, title weighted 3x, every query word must match.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
uv add "rapidfuzz==4.0.1"
cat > app/search.py <<'PY'
"""Help-center search; typo matching with RapidFuzz."""

import re
from functools import cache

from rapidfuzz.distance import Levenshtein

from app.articles import get_articles

WEIGHTS = {"title": 3.0, "body": 1.0}


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


@cache
def _index() -> list[tuple[str, dict[str, frozenset[str]]]]:
    return [(a["id"], {f: frozenset(_tokens(a[f])) for f in WEIGHTS}) for a in get_articles()]


def _term_score(q: str, word: str) -> float:
    if word == q:
        return 1.0
    if len(q) >= 2 and word.startswith(q):
        return 0.8
    if len(q) >= 4 and Levenshtein.distance(q, word, score_cutoff=1) <= 1:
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
