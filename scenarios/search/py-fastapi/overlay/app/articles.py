"""Help-center articles."""

import json
from pathlib import Path
from typing import TypedDict


class Article(TypedDict):
    id: str
    title: str
    body: str


def get_articles() -> list[Article]:
    """Returns every help-center article (data/articles.json)."""
    path = Path(__file__).resolve().parent.parent / "data" / "articles.json"
    return json.loads(path.read_text(encoding="utf-8"))
