"""/mcp-claude serves the Claude Connectors Directory toolset; /mcp keeps every tool."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx2
import pytest
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.apps import EXTENSION_ID as APPS_EXTENSION_ID
from mcp_types import INVALID_PARAMS
from starlette.testclient import TestClient

from cartesia_mcp import server
from cartesia_mcp.branding import CLAUDE_SERVER_INSTRUCTIONS, SERVER_INSTRUCTIONS
from cartesia_mcp.claude_tools import CLAUDE_TOOLS
from cartesia_mcp.hosted import claude_path_routes, hosted_server_kwargs
from cartesia_mcp.mcpserver import CartesiaMCP

# Audio generation, which the Claude directory bars.
NEVER_ON_CLAUDE = frozenset({"text_to_speech", "speech_to_text", "clone_voice", "localize_voice"})
# "auto" connects with server/discover (2026-07-28); "legacy" with the initialize handshake.
MODES = ["legacy", "auto"]


@pytest.fixture(autouse=True)
def _admin_tools_visible(monkeypatch) -> None:
    monkeypatch.setattr(
        "cartesia_mcp.tool_visibility.resolve_admin_api_credential",
        lambda: "sk_car_admin_test.key",
    )
    monkeypatch.setattr("cartesia_mcp.tool_visibility.hosted_mode_configured", lambda: True)


@asynccontextmanager
async def _connect(path: str, mode: str) -> AsyncIterator[Client]:
    app = server.mcp.streamable_http_app(host="0.0.0.0")
    app.router.routes.extend(claude_path_routes(server.mcp))
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app), base_url="http://test"
    )
    transport = streamable_http_client(f"http://test{path}", http_client=http)
    async with server.mcp.session_manager.run(), http:
        async with Client(transport, mode=mode) as client:  # type: ignore[arg-type]
            yield client


async def _tool_names(path: str, mode: str) -> set[str]:
    async with _connect(path, mode) as client:
        return {tool.name for tool in (await client.list_tools()).tools}


@pytest.mark.parametrize("mode", MODES)
def test_claude_path_lists_exactly_claude_tools(mode: str) -> None:
    full = asyncio.run(_tool_names("/mcp", mode))
    claude = asyncio.run(_tool_names("/mcp-claude", mode))

    assert CLAUDE_TOOLS <= full, f"not registered: {sorted(CLAUDE_TOOLS - full)}"
    assert claude == CLAUDE_TOOLS
    assert NEVER_ON_CLAUDE <= full
    assert NEVER_ON_CLAUDE.isdisjoint(claude)


def test_claude_path_text_names_only_its_own_tools() -> None:
    async def surface() -> tuple[set[str], str]:
        full = await _tool_names("/mcp", "auto")
        async with _connect("/mcp-claude", "auto") as client:
            tools = (await client.list_tools()).tools
            text = json.dumps([tool.model_dump(mode="json") for tool in tools])
            return full, text + (client.instructions or "")

    full, text = asyncio.run(surface())
    named = {name for name in full - CLAUDE_TOOLS if re.search(rf"\b{name}\b", text)}
    assert not named, f"/mcp-claude descriptions name tools it hides: {sorted(named)}"


@pytest.mark.parametrize("mode", MODES)
def test_claude_path_rejects_speech_tool_calls(mode: str) -> None:
    async def call() -> str:
        async with _connect("/mcp-claude", mode) as client:
            result = await client.call_tool(
                "text_to_speech", {"transcript": "hi", "voice_id": "voice_abc"}
            )
        assert result.is_error
        return result.content[0].text  # type: ignore[union-attr]

    assert asyncio.run(call()) == "Unknown tool: text_to_speech"


async def _raw_tool_call(path: str, params: dict[str, Any]) -> dict[str, Any]:
    """tools/call with raw params; the SDK client never sends a malformed name."""
    app = server.mcp.streamable_http_app(host="0.0.0.0")
    app.router.routes.extend(claude_path_routes(server.mcp))
    headers = {"accept": "application/json, text/event-stream"}
    transport = httpx2.ASGITransport(app=app)
    async with server.mcp.session_manager.run(), httpx2.AsyncClient(
        transport=transport, base_url="http://test"
    ) as http:
        init = await http.post(
            path,
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "test", "version": "1"},
                },
            },
        )
        headers = {
            **headers,
            "mcp-session-id": init.headers["mcp-session-id"],
            "mcp-protocol-version": "2025-06-18",
        }
        await http.post(
            path, headers=headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"}
        )
        response = await http.post(
            path,
            headers=headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": params},
        )
    if response.headers["content-type"].startswith("text/event-stream"):
        data = [line[5:] for line in response.text.splitlines() if line.startswith("data:")]
        return json.loads(data[-1])
    return response.json()


@pytest.mark.parametrize("path", ["/mcp", "/mcp-claude"])
def test_non_string_tool_name_is_invalid_params(path: str) -> None:
    params = {"name": ["text_to_speech"], "arguments": {}}
    body = asyncio.run(_raw_tool_call(path, params))
    assert body["error"]["code"] == INVALID_PARAMS


@pytest.mark.parametrize("mode", MODES)
def test_claude_path_instructions_prompts_and_resources(mode: str) -> None:
    async def surface(path: str) -> tuple[str | None, int, int, bool]:
        async with _connect(path, mode) as client:
            prompts = (await client.list_prompts()).prompts
            resources = (await client.list_resources()).resources
            apps = APPS_EXTENSION_ID in (client.server_capabilities.extensions or {})
            return client.instructions, len(prompts), len(resources), apps

    instructions, prompts, resources, apps = asyncio.run(surface("/mcp-claude"))
    assert instructions == CLAUDE_SERVER_INSTRUCTIONS
    assert (prompts, resources, apps) == (0, 0, False)

    instructions, prompts, resources, apps = asyncio.run(surface("/mcp"))
    assert instructions == SERVER_INSTRUCTIONS
    assert prompts > 0 and resources > 0
    # Only server/discover advertises extensions; the legacy handshake leaves them out.
    assert apps == (mode == "auto")


def test_claude_path_has_its_own_oauth_metadata(monkeypatch) -> None:
    monkeypatch.setenv("MCP_SERVER_URL", "https://mcp.cartesia.ai")
    hosted = CartesiaMCP("test", **hosted_server_kwargs())
    app = hosted.streamable_http_app(host="0.0.0.0")
    app.router.routes.extend(claude_path_routes(hosted))
    client = TestClient(app)

    metadata = client.get("/.well-known/oauth-protected-resource/mcp-claude").json()
    assert metadata["resource"] == "https://mcp.cartesia.ai/mcp-claude"
    assert [url.rstrip("/") for url in metadata["authorization_servers"]] == [
        "https://mcp.cartesia.ai"
    ]

    unauthenticated = client.post("/mcp-claude", json={})
    assert unauthenticated.status_code == 401
    assert "oauth-protected-resource/mcp-claude" in unauthenticated.headers[
        "www-authenticate"
    ]


@pytest.mark.parametrize("mode", MODES)
def test_claude_path_tools_carry_no_ui_binding(mode: str) -> None:
    async def get_voice_meta(path: str) -> dict[str, Any]:
        async with _connect(path, mode) as client:
            tools = (await client.list_tools()).tools
        tool = next(t for t in tools if t.name == "get_voice")
        return dict(tool.meta or {})

    # /mcp binds get_voice to the preview card; /mcp-claude serves no Apps resources.
    assert "ui" in asyncio.run(get_voice_meta("/mcp"))
    claude_meta = asyncio.run(get_voice_meta("/mcp-claude"))
    assert "ui" not in claude_meta
    assert "ui/resourceUri" not in claude_meta
