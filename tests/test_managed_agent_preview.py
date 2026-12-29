"""MCP App binding for the Managed Agent preview, and its account-scoped calls."""

from __future__ import annotations

import asyncio
import re
from unittest.mock import patch

import httpx
import httpx2
import pytest
from cartesia import omit
from mcp.client import Client
from mcp.client.extension import advertise
from mcp.client.streamable_http import streamable_http_client
from mcp_types import Implementation

from cartesia_mcp import managed_agent_preview, server
from cartesia_mcp.api_version import CARTESIA_VERSION
from cartesia_mcp.branding import playground_agent_url
from cartesia_mcp.hosted import hosted_streamable_http_kwargs
from cartesia_mcp.mcp_request_log import McpRequestLogMiddleware

APPS = advertise(
    "io.modelcontextprotocol/ui", {"mimeTypes": ["text/html;profile=mcp-app"]}
)
AGENT_ID = "agent_test"


def test_card_is_self_contained_and_can_only_reach_the_call_api() -> None:
    async def read():
        async with Client(server.mcp, extensions=[APPS]) as client:
            return (await client.read_resource(managed_agent_preview.MANAGED_AGENT_PREVIEW_URI)).contents[0]

    card = asyncio.run(read())
    assert card.mime_type == "text/html;profile=mcp-app"
    assert not re.search(r"<script[^>]+src=", card.text)
    assert card.meta["ui"]["permissions"]["microphone"] == {}
    assert card.meta["ui"]["permissions"]["clipboardWrite"] == {}
    assert card.meta["ui"]["csp"]["connectDomains"] == ["wss://api.cartesia.ai"]
    # Claude rejects a card from a local server that sets a domain.
    assert "domain" not in card.meta["ui"]


# "auto" sends the client's name on every request; "legacy" sends it once, when connecting.
@pytest.mark.parametrize("mode", ["auto", "legacy"])
@pytest.mark.parametrize(
    ("client_name", "domain"),
    [
        # The example in Claude's docs:
        # https://claude.com/docs/connectors/building/mcp-apps/getting-started#set-ui-domain-for-claude
        ("claude-ai", "c3d80a4ed901ee05b21755a88273b4a4.claudemcpcontent.com"),
        ("mcp-Anthropic", "c3d80a4ed901ee05b21755a88273b4a4.claudemcpcontent.com"),
        ("codex", None),
    ],
)
def test_hosted_card_sends_the_claude_address_only_to_claude(
    monkeypatch, mode, client_name, domain
) -> None:
    monkeypatch.setenv("MCP_SERVER_URL", "https://example.com")

    async def read():
        app = server.mcp.streamable_http_app(**hosted_streamable_http_kwargs())
        app.add_middleware(McpRequestLogMiddleware)
        http = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            headers={"authorization": f"Bearer sk_car_{client_name}"},
        )
        transport = streamable_http_client("http://test/mcp", http_client=http)
        info = Implementation(name=client_name, version="1")
        async with server.mcp.session_manager.run(), http:
            async with Client(transport, mode=mode, client_info=info) as client:
                return (await client.read_resource(managed_agent_preview.MANAGED_AGENT_PREVIEW_URI)).contents[0]

    assert asyncio.run(read()).meta["ui"].get("domain") == domain


@patch("cartesia_mcp.mcp_app.client")
def test_preview_sends_unpublished_edits_without_starting_until_requested(
    client,
) -> None:
    client.agents.retrieve.return_value.name = "Parcel House"
    create_session = client.agents.sessions.create_websocket
    create_session.return_value.url = (
        "wss://api.cartesia.ai/v1/agents/websocket/agent_test"
    )
    create_session.return_value.token = "call-only-token"
    overrides = {"initial_message": "This is the unpublished greeting."}

    async def run() -> None:
        async with Client(server.mcp, extensions=[APPS]) as app:
            card = await app.call_tool(
                "preview_agent",
                {"agent_id": AGENT_ID, "config_overrides": overrides},
            )
            assert not card.is_error
            assert card.structured_content["agentName"] == "Parcel House"
            assert card.structured_content["changes"] == [
                {"id": "initial_message", "label": "Introduction", "included": True}
            ]
            assert card.meta["configOverrides"] == overrides
            create_session.assert_not_called()
            token = await app.call_tool(
                "preview_agent",
                {
                    "agent_id": AGENT_ID,
                    "config_overrides": overrides,
                    "start_call": True,
                },
            )
            assert not token.is_error
            url = httpx.URL(token.meta["session"]["url"])
            assert (url.host, url.path) == (
                "api.cartesia.ai",
                "/v1/agents/websocket/agent_test",
            )
            assert url.params["access_token"] == "call-only-token"
            assert url.params["cartesia_version"] == CARTESIA_VERSION
            assert "call-only-token" not in str(token.content)
            assert "call-only-token" not in str(token.structured_content)

    asyncio.run(run())
    client.agents.retrieve.assert_called_with(AGENT_ID)
    create_session.assert_called_once_with(
        AGENT_ID, config_overrides=overrides, dynamic_variables=omit
    )


@patch("cartesia_mcp.mcp_app.client")
def test_preview_rejects_edits_a_test_call_cannot_apply(client) -> None:
    async def run():
        async with Client(server.mcp, extensions=[APPS]) as app:
            return await app.call_tool(
                "preview_agent",
                {
                    "agent_id": AGENT_ID,
                    "config_overrides": {"audio": {"input": {"keyterms": ["Parcel"]}}},
                },
            )

    result = asyncio.run(run())
    assert result.is_error
    assert "config_overrides.audio.input" in result.content[0].text
    client.agents.retrieve.assert_not_called()


@pytest.mark.parametrize("extensions", [[APPS], None])
@patch("cartesia_mcp.mcp_app.client")
def test_preview_mentions_the_card_only_when_the_app_reports_support(
    client, extensions
) -> None:
    client.agents.retrieve.return_value.name = "Parcel House"

    async def run():
        async with Client(server.mcp, extensions=extensions) as app:
            return await app.call_tool("preview_agent", {"agent_id": AGENT_ID})

    result = asyncio.run(run())
    text = result.content[0].text
    assert ("in the card" in text) == bool(extensions)
    assert (playground_agent_url(AGENT_ID) in text) == (not extensions)
    # Apps can show the card without reporting support, so it always gets its data.
    assert result.structured_content["agentId"] == AGENT_ID
