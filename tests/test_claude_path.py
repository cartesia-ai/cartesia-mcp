"""/mcp-claude serves the Claude Connectors Directory toolset; /mcp keeps every tool."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
import pytest
from mcp.client import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.server.apps import EXTENSION_ID as APPS_EXTENSION_ID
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
