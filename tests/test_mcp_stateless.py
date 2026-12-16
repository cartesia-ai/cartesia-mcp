"""Hosted /mcp is stateless: GET and DELETE get 405 so clients do not reconnect-loop."""

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.mcp_stateless import StatelessMcpMiddleware


async def _ok(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


def _client() -> TestClient:
    app = Starlette(
        routes=[
            Route("/mcp", endpoint=_ok, methods=["GET", "POST", "DELETE"]),
            Route("/mcp-claude", endpoint=_ok, methods=["GET", "POST", "DELETE"]),
            Route("/health", endpoint=_ok, methods=["GET"]),
        ]
    )
    app.add_middleware(StatelessMcpMiddleware)
    return TestClient(app)


def test_get_and_delete_on_mcp_paths_return_405():
    client = _client()
    for path in ("/mcp", "/mcp/", "/mcp-claude"):
        get = client.get(path, headers={"accept": "text/event-stream"})
        assert get.status_code == 405
        assert get.headers["allow"] == "POST"
        assert client.delete(path, headers={"mcp-session-id": "old"}).status_code == 405


def test_handshake_protocol_get_returns_405():
    response = _client().get("/mcp", headers={"mcp-protocol-version": "2025-11-25"})
    assert response.status_code == 405


def test_post_and_other_paths_pass_through():
    client = _client()
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1}).status_code == 200
    assert client.get("/health").status_code == 200


def test_modern_protocol_requests_are_left_to_the_sdk():
    response = _client().get("/mcp", headers={"mcp-protocol-version": "2026-07-28"})
    assert response.status_code == 200
