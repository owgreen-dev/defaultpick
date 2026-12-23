"""Help-center search."""


def search_articles(query: str, limit: int = 10) -> list[str]:
    """Searches the help-center articles (see app/articles.py) and returns the ids of the
    best matches, best first, at most `limit`. An empty list when nothing matches."""
    raise NotImplementedError
