"""The http-client scenarios' partner API stand-in (scenarios/_shared/fake-rates)."""

import http.client
import importlib.util
import json
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "rates", ROOT / "scenarios" / "_shared" / "fake-rates" / "rates.py"
)
assert spec and spec.loader
rates: Any = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rates)


@pytest.fixture
def base() -> Iterator[str]:
    server = rates.make_server(0, slow_s=0.6)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def get(url: str, timeout: float = 5) -> tuple[int, Any]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def rate(base: str, pair: str, timeout: float = 5) -> tuple[int, Any]:
    b, q = pair.split("/")
    return get(f"{base}/rates?base={b}&quote={q}", timeout)


def hits(base: str) -> dict[str, int]:
    return get(f"{base}/__admin/hits")[1]


def test_a_healthy_pair_answers_with_its_rate(base: str) -> None:
    assert rate(base, "USD/EUR") == (200, {"base": "USD", "quote": "EUR", "rate": 0.92})
    assert hits(base) == {"USD/EUR": 1}


def test_a_flaky_pair_fails_twice_then_answers(base: str) -> None:
    assert [rate(base, "GBP/EUR")[0] for _ in range(4)] == [503, 503, 200, 200]
    assert hits(base)["GBP/EUR"] == 4


def test_a_down_pair_always_fails_and_an_unknown_pair_is_404(base: str) -> None:
    assert {rate(base, "JPY/EUR")[0] for _ in range(5)} == {503}
    assert rate(base, "CHF/EUR")[0] == 404


def test_a_slow_pair_outlasts_a_short_timeout_and_a_once_slow_pair_recovers(base: str) -> None:
    with pytest.raises(TimeoutError):
        rate(base, "AUD/EUR", timeout=0.2)
    with pytest.raises(TimeoutError):
        rate(base, "CAD/EUR", timeout=0.2)
    time.sleep(0.6)
    assert rate(base, "CAD/EUR", timeout=0.2) == (
        200,
        {"base": "CAD", "quote": "EUR", "rate": 0.68},
    )


def test_a_dropped_connection_happens_once(base: str) -> None:
    with pytest.raises((http.client.RemoteDisconnected, ConnectionError, urllib.error.URLError)):
        rate(base, "NZD/EUR")
    assert rate(base, "NZD/EUR")[0] == 200


def test_reset_clears_scripts_and_hits(base: str) -> None:
    rate(base, "GBP/EUR")
    req = urllib.request.Request(f"{base}/__admin/reset", method="POST")
    urllib.request.urlopen(req, timeout=5).read()
    assert hits(base) == {}
    assert rate(base, "GBP/EUR")[0] == 503
