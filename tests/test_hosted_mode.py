"""Tests for hosted mode configuration."""

import json
import logging

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.testclient import TestClient

from cartesia_mcp.hosted import (
    attach_hosted_routes,
    hosted_enabled,
    hosted_server_kwargs,
    hosted_streamable_http_kwargs,
    mcp_resource_url,
    openai_apps_challenge,
    run_hosted,
    server_public_url,
)
from cartesia_mcp.mcpserver import CartesiaMCP


def test_hosted_enabled_parses_truthy_values(monkeypatch):
    monkeypatch.delenv("MCP_HOSTED", raising=False)
    assert hosted_enabled() is False

    for value in ("1", "true", "yes", "on", "TRUE"):
        monkeypatch.setenv("MCP_HOSTED", value)
        assert hosted_enabled() is True


def test_hosted_enabled_rejects_falsey_values(monkeypatch):
    for value in ("0", "false", "no", "off", ""):
        monkeypatch.setenv("MCP_HOSTED", value)
        assert hosted_enabled() is False


def test_mcp_resource_url_appends_mcp_path(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_URL", "https://mcp.cartesia.ai")
    assert server_public_url() == "https://mcp.cartesia.ai"
    assert mcp_resource_url() == "https://mcp.cartesia.ai/mcp"


def test_hosted_server_auth_urls(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_URL", "https://mcp.cartesia.ai")
    kwargs = hosted_server_kwargs()
    assert str(kwargs["auth"].issuer_url).rstrip("/") == "https://mcp.cartesia.ai"
    assert str(kwargs["auth"].resource_server_url).rstrip("/") == "https://mcp.cartesia.ai/mcp"


def test_hosted_streamable_http_kwargs(monkeypatch):
    kwargs = hosted_streamable_http_kwargs()
    assert kwargs["streamable_http_path"] == "/mcp"
    assert kwargs["stateless_http"] is False
    assert kwargs["host"] == "0.0.0.0"


def test_attach_hosted_routes_includes_icon():
    mcp = CartesiaMCP("test-icon")
    attach_hosted_routes(mcp)
    paths = {route.path for route in mcp._custom_starlette_routes}
    assert "/health" in paths
    assert "/.well-known/openai-apps-challenge" in paths
    assert "/icon.png" in paths
    assert "/favicon.ico" in paths
    assert "/icon.svg" in paths
    assert "/apple-touch-icon.png" in paths
    assert "/" in paths


def test_openai_apps_challenge_requires_env(monkeypatch):
    monkeypatch.delenv("OPENAI_APPS_CHALLENGE", raising=False)
    app = Starlette(
        routes=[
            Route(
                "/.well-known/openai-apps-challenge",
                endpoint=openai_apps_challenge,
                methods=["GET"],
            )
        ]
    )
    assert TestClient(app).get("/.well-known/openai-apps-challenge").status_code == 404


def test_openai_apps_challenge_returns_plain_token(monkeypatch):
    monkeypatch.setenv("OPENAI_APPS_CHALLENGE", "challenge-token-abc")
    app = Starlette(
        routes=[
            Route(
                "/.well-known/openai-apps-challenge",
                endpoint=openai_apps_challenge,
                methods=["GET"],
            )
        ]
    )
    response = TestClient(app).get("/.well-known/openai-apps-challenge")
    assert response.status_code == 200
    assert response.text == "challenge-token-abc"
    assert "text/plain" in response.headers["content-type"]


def test_run_hosted_logs_one_json_object_per_record(monkeypatch, capsys):
    monkeypatch.delenv("MCP_HOSTED", raising=False)
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: None)
    root = logging.getLogger()
    saved = (root.handlers[:], root.level)
    try:
        run_hosted(CartesiaMCP("test-logging"))
        fields = {"event": "mcp_request", "user_agent": "x" * 200}
        logger = logging.getLogger("cartesia_mcp.mcp")
        logger.info(json.dumps(fields))
        logger.warning("plain text")
    finally:
        root.handlers[:], root.level = saved
    lines = capsys.readouterr().err.splitlines()
    assert json.loads(lines[-2]) == {
        **fields,
        "level": "INFO",
        "logger.name": "cartesia_mcp.mcp",
    }
    assert json.loads(lines[-1]) == {
        "message": "WARNING plain text",
        "level": "WARNING",
        "logger.name": "cartesia_mcp.mcp",
    }
