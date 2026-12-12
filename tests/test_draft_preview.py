"""Keep the MCP card on the current Playground bundle and its calls account-scoped."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import httpx
from mcp.client import Client
from mcp.client.extension import advertise

from cartesia_mcp import draft_preview, server

APPS = advertise(
    "io.modelcontextprotocol/ui", {"mimeTypes": ["text/html;profile=mcp-app"]}
)
AGENT_ID = "agent_test"


def test_resource_read_loads_the_latest_playground_bundle() -> None:
    marker = '<meta name="cartesia-mcp-app" content="draft-preview-v1">'
    reads = iter(["First deployment", "Second deployment"])

    def respond(request: httpx.Request) -> httpx.Response:
        assert (
            str(request.url)
            == "https://play.cartesia.ai/mcp/draft-preview-v1/index.html"
        )
        assert "authorization" not in request.headers
        return httpx.Response(
            200,
            text=f"{marker}<p>{next(reads)}</p>",
            headers={"Content-Type": "text/html"},
        )

    async def read_twice() -> list[str | bytes]:
        async with Client(server.mcp, extensions=[APPS]) as client:
            results = []
            for _ in range(2):
                result = await client.read_resource(draft_preview.DRAFT_PREVIEW_URI)
                item = result.contents[0]
                assert item.mime_type == "text/html;profile=mcp-app"
                assert item.meta is not None
                assert item.meta["ui"]["permissions"]["microphone"] == {}
                results.append(item.text)
            return results

    with patch(
        "cartesia_mcp.draft_preview.httpx.AsyncClient",
        side_effect=lambda **_: real_client(transport=httpx.MockTransport(respond)),
    ):
        first, second = asyncio.run(read_twice())
    assert first == f"{marker}<p>First deployment</p>"
    assert second == f"{marker}<p>Second deployment</p>"


real_client = httpx.AsyncClient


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
            assert token.meta["session"]["token"] == "call-only-token"
            assert "call-only-token" not in str(token.content)
            assert token.structured_content is None

    asyncio.run(run())
    client.agents.retrieve.assert_called_once_with(AGENT_ID)
    assert client.post.call_args.args == ("/v1/agents/websocket/agent_test/sessions",)
    assert client.post.call_args.kwargs["body"] == {"config_overrides": overrides}
