"""MCP App binding for Draft Preview, and its account-scoped calls."""

from __future__ import annotations

import asyncio
import re
from unittest.mock import patch

import httpx
from cartesia import omit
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
    create_session = client.agents.sessions.create_websocket
    create_session.return_value.url = (
        "wss://api.cartesia.ai/v1/agents/websocket/agent_test"
    )
    create_session.return_value.token = "call-only-token"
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
            create_session.assert_not_called()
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
    create_session.assert_called_once_with(
        AGENT_ID, config_overrides=overrides, dynamic_variables=omit
    )


@patch("cartesia_mcp.mcp_app.client")
def test_preview_rejects_edits_a_test_call_cannot_apply(client) -> None:
    async def run():
        async with Client(server.mcp, extensions=[APPS]) as app:
            return await app.call_tool(
                "preview_agent_draft",
                {
                    "agent_id": AGENT_ID,
                    "config_overrides": {"audio": {"input": {"keyterms": ["Parcel"]}}},
                },
            )

    result = asyncio.run(run())
    assert result.is_error
    assert "config_overrides.audio.input" in result.content[0].text
    client.agents.retrieve.assert_not_called()
