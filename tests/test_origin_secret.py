"""Origin secret check for hosted MCP and OAuth routes."""

import logging

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.origin_secret import OriginSecretMiddleware
from cartesia_mcp.register_rate_limit import register_client_ip

SECRET = "origin-secret-value"


async def _ok(_: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


def _client() -> TestClient:
    app = Starlette(
        routes=[
            Route("/mcp", endpoint=_ok, methods=["POST"]),
            Route("/authorize", endpoint=_ok, methods=["GET"]),
            Route("/health", endpoint=_ok, methods=["GET"]),
        ]
    )
    app.add_middleware(OriginSecretMiddleware)
    return TestClient(app)


def _request(headers: dict[str, str]) -> Request:
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": "/register",
            "raw_path": b"/register",
            "query_string": b"",
            "headers": [
                (key.encode(), value.encode()) for key, value in headers.items()
            ],
            "client": ("127.0.0.1", 123),
            "server": ("mcp.cartesia.ai", 443),
        }
    )


def test_log_only_allows_a_missing_secret(monkeypatch, caplog):
    monkeypatch.setenv("MCP_ORIGIN_SECRET", SECRET)
    monkeypatch.delenv("MCP_ORIGIN_SECRET_ENFORCE", raising=False)
    with caplog.at_level(logging.WARNING):
        response = _client().post("/mcp")
    assert response.status_code == 200
    assert SECRET not in caplog.text


def test_enforce_rejects_mcp_and_oauth_only(monkeypatch):
    monkeypatch.setenv("MCP_ORIGIN_SECRET", SECRET)
    monkeypatch.setenv("MCP_ORIGIN_SECRET_ENFORCE", "true")
    client = _client()
    assert client.post("/mcp").status_code == 403
    assert client.get("/authorize").status_code == 403
    assert client.get("/health").status_code == 200
    allowed = client.post("/mcp", headers={"x-origin-secret": SECRET})
    assert allowed.status_code == 200


def test_register_ip_trusts_cloudflare_only_with_the_secret(monkeypatch):
    monkeypatch.setenv("MCP_ORIGIN_SECRET", SECRET)
    headers = {
        "cf-connecting-ip": "203.0.113.9",
        "x-forwarded-for": "198.51.100.1",
    }
    trusted = _request({**headers, "x-origin-secret": SECRET})
    spoofed = _request({**headers, "x-origin-secret": "wrong"})
    assert register_client_ip(trusted) == "203.0.113.9"
    assert register_client_ip(spoofed) == "198.51.100.1"
