"""Our embedding model. It runs locally and returns 256-dimensional unit vectors, so
cosine similarity equals the dot product. Texts that share words land close together."""

import math
import re

DIM = 256
_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "so",
        "the",
        "then",
        "there",
        "this",
        "to",
        "up",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "you",
        "your",
    ]
)


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def _fnv1a(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def embed(text: str) -> list[float]:
    """Returns the embedding of `text`: DIM floats with unit length (all zeros if the
    text has no content words)."""
    v = [0.0] * DIM
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word in _STOP:
            continue
        h = _fnv1a(_stem(word))
        v[h % DIM] += 1.0 if (h >> 16) & 1 else -1.0
    norm = math.sqrt(sum(x * x for x in v))
    return [x / norm for x in v] if norm else v


def embed_article(title: str, body: str) -> list[float]:
    """The vector for an article: its title and body embedded together."""
    return embed(f"{title}\n{body}")
