"""The fake mail server's port router: direct TLS and server-speaks-first SMTP on one port."""

from __future__ import annotations

import importlib.util
import socket
import threading
from collections.abc import Generator
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scenarios/_shared/fakemail/smtpmux.py"
spec = importlib.util.spec_from_file_location("smtpmux", SCRIPT)
assert spec and spec.loader
smtpmux = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smtpmux)


def _backend(name: bytes) -> int:
    """Greets with its name, then echoes what it gets."""
    srv = socket.create_server(("127.0.0.1", 0))

    def talk(c: socket.socket) -> None:
        with c:
            c.sendall(name)
            while data := c.recv(4096):
                c.sendall(data)

    def loop() -> None:
        while True:
            c, _ = srv.accept()
            threading.Thread(target=talk, args=(c,), daemon=True).start()

    threading.Thread(target=loop, daemon=True).start()
    return srv.getsockname()[1]


@pytest.fixture
def port() -> Generator[int]:
    srv = socket.create_server(("127.0.0.1", 0))
    tls, plain = _backend(b"TLS!"), _backend(b"220 ")
    threading.Thread(
        target=smtpmux.serve, args=(srv, tls, plain), kwargs={"wait": 0.3}, daemon=True
    ).start()
    yield srv.getsockname()[1]
    srv.close()


def _exact(c: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n and (part := c.recv(n - len(data))):
        data += part
    return data


def test_tls_first_goes_to_the_tls_port_with_no_byte_lost(port: int) -> None:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.sendall(b"\x16\x03\x01hello")
        assert _exact(c, 12) == b"TLS!\x16\x03\x01hello"


def test_silent_client_gets_the_smtp_greeting(port: int) -> None:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        assert _exact(c, 4) == b"220 "
        c.sendall(b"EHLO x")
        assert _exact(c, 6) == b"EHLO x"


def test_early_plain_text_goes_to_the_smtp_port(port: int) -> None:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.sendall(b"EHLO x")
        assert _exact(c, 10) == b"220 EHLO x"


def test_survives_clients_that_hang_up_and_many_at_once(port: int) -> None:
    for _ in range(5):
        socket.create_connection(("127.0.0.1", port), timeout=5).close()
    conns = [socket.create_connection(("127.0.0.1", port), timeout=5) for _ in range(20)]
    for i, c in enumerate(conns):
        if i % 2:
            c.sendall(b"\x16")
    for i, c in enumerate(conns):
        assert _exact(c, 4) == (b"TLS!" if i % 2 else b"220 ")
        c.close()
