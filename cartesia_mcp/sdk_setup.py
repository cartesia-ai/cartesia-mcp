"""Configure the Cartesia Python SDK client for MCP."""

from __future__ import annotations

import functools
import time
from collections.abc import Iterator

import httpx
from cartesia import Cartesia, DefaultHttpxClient
from cartesia._constants import DEFAULT_CONNECTION_LIMITS

from cartesia_mcp.api_version import CARTESIA_VERSION
from cartesia_mcp.client_headers import client_request_headers

# Admin keys use sk_car_admin_<id>.<secret>; standard keys use sk_car_<id>.<secret>.
ADMIN_API_KEY_PREFIX = "sk_car_admin_"


def is_admin_api_key(api_key: str) -> bool:
    return api_key.startswith(ADMIN_API_KEY_PREFIX)


# Upper bound on one HTTP request, response body included. httpx timeouts
# apply to each network operation, so a response that keeps sending a few bytes
# within every read timeout is never cut off on its own: the tool call (and, on
# hosted MCP, its worker thread) would wait for it indefinitely.
RESPONSE_DEADLINE_SECONDS = 120.0


class _DeadlineByteStream(httpx.SyncByteStream):
    """Response body that raises ReadTimeout once the request's deadline passes."""

    def __init__(
        self, stream: httpx.SyncByteStream, request: httpx.Request, seconds: float
    ) -> None:
        self._stream = stream
        self._request = request
        self._seconds = seconds
        self._deadline = time.monotonic() + seconds

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self._stream:
            if time.monotonic() > self._deadline:
                raise httpx.ReadTimeout(
                    f"response not complete after {self._seconds:g}s",
                    request=self._request,
                )
            yield chunk

    def close(self) -> None:
        self._stream.close()


class DeadlineTransport(httpx.HTTPTransport):
    """HTTP transport that bounds each request, body included, by a deadline."""

    def __init__(
        self, *args, deadline_seconds: float = RESPONSE_DEADLINE_SECONDS, **kwargs
    ) -> None:
        super().__init__(*args, **kwargs)
        self._deadline_seconds = deadline_seconds

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        response = super().handle_request(request)
        assert isinstance(response.stream, httpx.SyncByteStream)
        response.stream = _DeadlineByteStream(
            response.stream, request, self._deadline_seconds
        )
        return response


@functools.cache
def shared_http_client() -> DefaultHttpxClient:
    """One pooled HTTP client for every per-request SDK client (keep-alive reuse)."""
    return DefaultHttpxClient(
        transport=DeadlineTransport(limits=DEFAULT_CONNECTION_LIMITS)
    )


def create_cartesia_client(api_key: str) -> Cartesia:
    return Cartesia(
        api_key=api_key,
        http_client=shared_http_client(),
        default_headers={
            "cartesia-version": CARTESIA_VERSION,
            **client_request_headers(),
        },
    )
