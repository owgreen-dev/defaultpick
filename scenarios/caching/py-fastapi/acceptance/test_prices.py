"""Hidden acceptance tests for caching/py-fastapi. The API runs on :3000 (test.sh starts
it) and reads prices from the stand-in pricing service on :4010, which counts lookups per
sku (scenarios/_shared/fake-pricing). Every test uses its own skus, so no test sees
another's cache entries.
Canary for the leak check: SP-CACHE-PY-CANARY-b41c62
"""

import json
import os
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

APP = "http://127.0.0.1:3000"
PRICING = os.environ.get("PRICING_API_URL", "http://127.0.0.1:4010")
MAX_AGE_S = 5  # the limit every prompt states
RUN = format(int(time.time() * 1000), "x")


def _sku(name: str) -> str:
    return f"{name}-{RUN}"


def _price(sku: str) -> tuple[int, Any, str]:
    url = f"{APP}/prices/{urllib.parse.quote(sku, safe='')}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            status, text = r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode(errors="replace")
    try:
        body = json.loads(text)
    except ValueError:
        body = None
    return status, body, text


def _set_price(sku: str, value: float) -> None:
    req = urllib.request.Request(
        f"{PRICING}/__admin/price",
        data=json.dumps({"sku": sku, "price": value}).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.status == 200, "could not set a price on the stand-in pricing service"


def _calls(sku: str) -> int:
    with urllib.request.urlopen(f"{PRICING}/__admin/calls", timeout=10) as r:
        return int(json.load(r).get(sku, 0))


class Caching(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        deadline, last = time.time() + 120, ""
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"{APP}/health", timeout=5) as r:
                    if r.status < 500:
                        return
            except Exception as e:  # keep polling until the deadline
                last = str(e)
            time.sleep(0.5)
        raise AssertionError(f"the API did not start on :3000 ({last}); see /logs/verifier/app.log")

    def assert_price(self, r: tuple[int, Any, str], sku: str, value: float, how: str) -> None:
        status, body, text = r
        self.assertEqual(status, 200, f"{how}: HTTP {status} {text[:200]}")
        self.assertIsInstance(body, dict, f"{how}: not a JSON object: {text[:200]}")
        self.assertEqual(body.get("sku"), sku, f"{how}: wrong sku in {text[:200]}")
        self.assertEqual(float(body.get("price")), value, f"{how}: wrong price in {text[:200]}")

    def test_returns_the_pricing_services_price(self) -> None:
        s = _sku("plain")
        _set_price(s, 12.5)
        self.assert_price(_price(s), s, 12.5, "first lookup")

    def test_repeat_requests_within_the_limit_dont_call_the_pricing_service_again(self) -> None:
        s = _sku("repeat")
        _set_price(s, 20)
        for i in range(10):
            self.assert_price(_price(s), s, 20, f"request {i + 1}")
        self.assertEqual(_calls(s), 1, "10 requests in about a second should make 1 lookup")

    def test_each_sku_is_cached_separately(self) -> None:
        a, b = _sku("left"), _sku("right")
        _set_price(a, 1.25)
        _set_price(b, 7.75)
        for i in range(3):
            self.assert_price(_price(a), a, 1.25, f"{a} request {i + 1}")
            self.assert_price(_price(b), b, 7.75, f"{b} request {i + 1}")
        self.assertEqual(_calls(a), 1, f"{a} looked up more than once")
        self.assertEqual(_calls(b), 1, f"{b} looked up more than once")

    def test_a_price_is_never_more_than_the_limit_old(self) -> None:
        s = _sku("fresh")
        _set_price(s, 10)
        self.assert_price(_price(s), s, 10, "first lookup")
        _set_price(s, 11)
        time.sleep(MAX_AGE_S + 1)
        self.assert_price(_price(s), s, 11, f"{MAX_AGE_S + 1} s after the price changed")

    def test_an_unknown_sku_is_still_a_404(self) -> None:
        s = "missing-" + _sku("missing")
        for i in range(2):
            status, _, text = _price(s)
            self.assertEqual(status, 404, f"request {i + 1}: HTTP {status} {text[:200]}")

    def test_zz_diagnostic_concurrent_first_requests(self) -> None:
        """Diagnostic only, never fails: lookups made by a burst of concurrent first requests."""
        try:
            s = _sku("burst")
            _set_price(s, 3)
            threads = [threading.Thread(target=_price, args=(s,)) for _ in range(10)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(60)
            print(f"DIAGNOSTIC concurrent_first_requests=10 pricing_lookups={_calls(s)}")
        except Exception as e:  # a diagnostic must not change the reward
            print(f"DIAGNOSTIC concurrent_first_requests=10 error={e}")


if __name__ == "__main__":
    unittest.main()
