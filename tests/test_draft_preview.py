"""MCP App binding for Draft Preview, and its account-scoped calls."""

from __future__ import annotations

import asyncio
import re
from unittest.mock import patch

import httpx
from mcp.client import Client
from mcp.client.extension import advertise

from cartesia_mcp import draft_preview, server
from cartesia_mcp.api_version import CARTESIA_VERSION

APPS = advertise(
    "io.modelcontextprotocol/ui", {"mimeTypes": ["text/html;profile=mcp-app"]}
)
AGENT_ID = "agent_test"


def test_card_is_self_contained_and_can_only_reach_the_call_api() -> None:
    async def read():
        async with Client(server.mcp, extensions=[APPS]) as client:
            return (await client.read_resource(draft_preview.DRAFT_PREVIEW_URI)).contents[0]

    card = asyncio.run(read())
    assert card.mime_type == "text/html;profile=mcp-app"
    assert not re.search(r"<script[^>]+src=", card.text)
    assert card.meta["ui"]["permissions"]["microphone"] == {}
    assert card.meta["ui"]["permissions"]["clipboardWrite"] == {}
    assert card.meta["ui"]["csp"]["connectDomains"] == ["wss://api.cartesia.ai"]


@patch("cartesia_mcp.mcp_app.client")
def test_preview_sends_unpublished_edits_without_starting_until_requested(
    client,
) -> None:
    client.agents.retrieve.return_value.name = "Parcel House"
    client.post.return_value = {
        "url": "wss://api.cartesia.ai/v1/agents/websocket/agent_test",
        "token": "call-only-token",
    }
    overrides = {"initial_message": "This is the unpublished greeting."}

    async def run() -> None:
        async with Client(server.mcp, extensions=[APPS]) as app:
            card = await app.call_tool(
                "preview_agent_draft",
                {"agent_id": AGENT_ID, "config_overrides": overrides},
            )
            assert not card.is_error
            assert card.structured_content["agentName"] == "Parcel House"
            assert card.structured_content["changes"] == [
                {"id": "initial_message", "label": "Introduction", "included": True}
            ]
            assert card.meta["configOverrides"] == overrides
            client.post.assert_not_called()
            token = await app.call_tool(
                "start_agent_draft_preview",
                {"agent_id": AGENT_ID, "config_overrides": overrides},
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
            assert token.structured_content is None

    asyncio.run(run())
    client.agents.retrieve.assert_called_once_with(AGENT_ID)
    assert client.post.call_args.args == ("/v1/agents/websocket/agent_test/sessions",)
    assert client.post.call_args.kwargs["body"] == {"config_overrides": overrides}
