"""Client for the internal pricing service.

Each lookup is a network round trip (about 300 ms) and the pricing team bills us per
request.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    sku: str
    price: float
    currency: str


def _base_url() -> str:
    """Base URL of the pricing service. Override with PRICING_API_URL."""
    return os.environ.get("PRICING_API_URL", "http://localhost:4010")


def fetch_price(sku: str) -> Price | None:
    """Looks up the current price of a product. Returns None for an unknown sku."""
    url = f"{_base_url()}/prices/{urllib.parse.quote(sku, safe='')}"
    try:
        with urllib.request.urlopen(url, timeout=10) as res:
            body = json.load(res)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise RuntimeError(f"pricing service: HTTP {e.code}") from e
    return Price(body["sku"], float(body["price"]), body["currency"])
