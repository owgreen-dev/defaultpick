"""One SMTP port for both kinds of client (StackPicks email verifiers).

Real providers offer STARTTLS (587) and direct TLS (465); the agent's code reads one
SMTP_PORT and the verifier can't know which kind it wants. A client that wants direct TLS
speaks first, with a TLS record (byte 0x16); any other SMTP client waits for the greeting.
So: look at the first byte without taking it, then pass the connection on unchanged to
MailDotNull's direct-TLS or STARTTLS port. `python3 smtpmux.py 1587 1465 2587`. Stdlib only.
Canonical copy: scenarios/_shared/fakemail/ (tests/test_scenario_library.py keeps copies equal).
"""

from __future__ import annotations

import contextlib
import socket
import sys
import threading

TLS_RECORD = b"\x16"
WAIT_S = 1.0  # a direct-TLS client speaks as soon as it is connected


def _pipe(src: socket.socket, dst: socket.socket) -> None:
    with contextlib.suppress(OSError):
        while data := src.recv(65536):
            dst.sendall(data)
    with contextlib.suppress(OSError):
        dst.shutdown(socket.SHUT_WR)


def _handle(client: socket.socket, tls_port: int, plain_port: int, wait: float) -> None:
    with client, contextlib.suppress(OSError):
        client.settimeout(wait)
        try:
            first = client.recv(1, socket.MSG_PEEK)
        except TimeoutError:
            first = None
        if first == b"":
            return
        client.settimeout(None)
        port = tls_port if first == TLS_RECORD else plain_port
        with socket.create_connection(("127.0.0.1", port)) as server:
            back = threading.Thread(target=_pipe, args=(server, client), daemon=True)
            back.start()
            _pipe(client, server)
            back.join()


def serve(srv: socket.socket, tls_port: int, plain_port: int, wait: float = WAIT_S) -> None:
    while True:
        try:
            client, _ = srv.accept()
        except OSError:
            return
        threading.Thread(
            target=_handle, args=(client, tls_port, plain_port, wait), daemon=True
        ).start()


if __name__ == "__main__":
    listen, tls, plain = map(int, sys.argv[1:4])
    with socket.create_server(("127.0.0.1", listen), backlog=64) as server:
        serve(server, tls, plain)
