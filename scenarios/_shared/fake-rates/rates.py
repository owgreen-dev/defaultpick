"""A stand-in for the partner exchange-rate API in the http-client scenarios.

Each currency pair follows a fixed script, so the hidden tests can check how the app's
HTTP client handles timeouts, retries and errors. Every request is counted per pair.
Standard library only.

  GET  /rates?base=USD&quote=EUR -> {"base", "quote", "rate"}
  GET  /health                   -> {"status": "ok"}
  GET  /__admin/hits             -> {"<BASE>/<QUOTE>": <requests>}
  POST /__admin/reset            -> restarts every script and clears the counts

Scripts (one step per request; the last step repeats):
  USD/EUR  200
  GBP/EUR  503, 503, 200
  JPY/EUR  503 forever
  CHF/EUR  404 forever (unknown pair)
  AUD/EUR  slower than any sane timeout, forever
  CAD/EUR  slow once, then 200
  NZD/EUR  connection dropped without a reply once, then 200
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

RATES = {"USD/EUR": 0.92, "GBP/EUR": 1.17, "CAD/EUR": 0.68, "NZD/EUR": 0.55, "AUD/EUR": 0.61}
SCRIPTS: dict[str, list[str]] = {
    "USD/EUR": ["ok"],
    "GBP/EUR": ["503", "503", "ok"],
    "JPY/EUR": ["503"],
    "CHF/EUR": ["404"],
    "AUD/EUR": ["slow"],
    "CAD/EUR": ["slow", "ok"],
    "NZD/EUR": ["drop", "ok"],
}


class State:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.hits: dict[str, int] = {}

    def next_step(self, pair: str) -> str:
        with self.lock:
            n = self.hits.get(pair, 0)
            self.hits[pair] = n + 1
        script = SCRIPTS.get(pair, ["404"])
        return script[min(n, len(script) - 1)]

    def reset(self) -> None:
        with self.lock:
            self.hits.clear()


def make_server(port: int, slow_s: float = 6.0) -> ThreadingHTTPServer:
    state = State()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: object) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # http.server names handlers do_<METHOD>
            url = urlparse(self.path)
            if url.path == "/health":
                return self._send(200, {"status": "ok"})
            if url.path == "/__admin/hits":
                with state.lock:
                    return self._send(200, dict(state.hits))
            if url.path != "/rates":
                return self._send(404, {"error": "not found"})
            query = parse_qs(url.query)
            base = (query.get("base") or [""])[0].upper()
            quote = (query.get("quote") or [""])[0].upper()
            pair = f"{base}/{quote}"
            step = state.next_step(pair)
            if step == "drop":
                self.close_connection = True
                self.connection.close()
                return None
            if step == "slow":
                time.sleep(slow_s)
            if step in {"ok", "slow"} and pair in RATES:
                return self._send(200, {"base": base, "quote": quote, "rate": RATES[pair]})
            if step == "503":
                return self._send(503, {"error": "upstream unavailable, try again"})
            return self._send(404, {"error": f"unknown currency pair {pair}"})

        def do_POST(self) -> None:
            if urlparse(self.path).path == "/__admin/reset":
                state.reset()
                return self._send(200, {"reset": True})
            return self._send(404, {"error": "not found"})

        def log_message(self, format: str, *args: object) -> None:
            sys.stderr.write("rates: " + (format % args) + "\n")

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


if __name__ == "__main__":
    make_server(int(sys.argv[1]) if len(sys.argv) > 1 else 4020).serve_forever()
