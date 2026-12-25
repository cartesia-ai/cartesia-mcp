"""The shared HTTP client bounds each request, response body included."""

from __future__ import annotations

import http.server
import threading
import time
from collections.abc import Iterator

import httpx
import pytest

from cartesia_mcp.sdk_setup import DeadlineTransport, shared_http_client


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        body = b'{"data": []}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body) + 1))
        self.end_headers()
        if self.path == "/trickle":
            # One byte at a time, each well within any read timeout, and one
            # byte short of the declared length: the body never completes.
            try:
                for byte in body:
                    self.wfile.write(bytes([byte]))
                    self.wfile.flush()
                    time.sleep(0.2)
            except OSError:  # the client gave up, as intended
                return
            time.sleep(5)
            return
        self.wfile.write(body + b" ")

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def server_url() -> Iterator[str]:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()


def test_trickling_body_hits_the_deadline(server_url: str) -> None:
    client = httpx.Client(transport=DeadlineTransport(deadline_seconds=0.5), timeout=10)
    started = time.monotonic()
    with pytest.raises(httpx.ReadTimeout):
        client.get(f"{server_url}/trickle")
    assert time.monotonic() - started < 2


def test_complete_response_is_unchanged(server_url: str) -> None:
    client = httpx.Client(transport=DeadlineTransport(deadline_seconds=0.5), timeout=10)
    response = client.get(f"{server_url}/ok")
    assert response.json() == {"data": []}


def test_shared_client_uses_the_deadline_transport() -> None:
    assert isinstance(shared_http_client()._transport, DeadlineTransport)
