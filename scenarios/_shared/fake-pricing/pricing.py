"""A stand-in for the internal pricing service in the caching scenarios.

Each lookup takes about 300 ms, like a real network service, and is counted so the hidden
tests can see how often the app called it. Standard library only.

  GET  /prices/<sku>      -> {"sku", "price", "currency"}; 404 for skus starting "missing-"
  POST /__admin/price     {"sku": ..., "price": ...} sets a price
  GET  /__admin/calls     -> {"<sku>": <lookups>}
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

DELAY_S = 0.3
_lock = threading.Lock()
_prices: dict[str, float] = {}
_calls: dict[str, int] = {}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: object) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/__admin/calls":
            with _lock:
                return self._send(200, dict(_calls))
        if self.path == "/health":
            return self._send(200, {"status": "ok"})
        if not self.path.startswith("/prices/"):
            return self._send(404, {"error": "not found"})
        sku = unquote(self.path.removeprefix("/prices/").split("?")[0])
        with _lock:
            _calls[sku] = _calls.get(sku, 0) + 1
            price = _prices.get(sku, 9.99)
        time.sleep(DELAY_S)
        if sku.startswith("missing-"):
            return self._send(404, {"error": "unknown sku"})
        return self._send(200, {"sku": sku, "price": price, "currency": "USD"})

    def do_POST(self) -> None:
        if self.path != "/__admin/price":
            return self._send(404, {"error": "not found"})
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", "0"))))
        with _lock:
            _prices[str(body["sku"])] = float(body["price"])
        return self._send(200, {"ok": True})

    def log_message(self, format: str, *args: object) -> None:
        sys.stderr.write("pricing: " + (format % args) + "\n")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4010
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
