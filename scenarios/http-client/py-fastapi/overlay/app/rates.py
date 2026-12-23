"""Exchange rates from the partner API at RATES_API_URL.

GET {RATES_API_URL}/rates?base=USD&quote=EUR returns {"base": "USD", "quote": "EUR",
"rate": 0.92}.
"""


def get_rate(base: str, quote: str) -> float:
    """Return how many units of `quote` one unit of `base` buys.

    Raises if the partner API can't provide the rate.
    """
    raise NotImplementedError
