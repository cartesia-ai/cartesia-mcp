"""What every inline card (MCP App) must get right."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from cartesia.types import Voice
from mcp.client import Client

import cartesia_mcp.server as server
from cartesia_mcp import cards
from cartesia_mcp.managed_agent_preview import MANAGED_AGENT_PREVIEW_URI
from cartesia_mcp.tts_player import TTS_PLAYER_URI
from cartesia_mcp.voice_preview import VOICE_PREVIEW_URI

FILES = ["https://files.cartesia.ai"]
# A new permission or site is a security decision, so changing a card's access must fail here.
ACCESS = {
    TTS_PLAYER_URI: (
        {"clipboardWrite": {}},
        {"connectDomains": FILES, "resourceDomains": FILES},
    ),
    VOICE_PREVIEW_URI: ({"clipboardWrite": {}}, {}),
    MANAGED_AGENT_PREVIEW_URI: (
        {"clipboardWrite": {}, "microphone": {}},
        {"connectDomains": ["wss://api.cartesia.ai"]},
    ),
}


def _read(uri: str):
    async def run():
        async with Client(server.mcp) as client:
            return (await client.read_resource(uri)).contents[0]

    return asyncio.run(run())


@pytest.mark.parametrize("uri", ACCESS)
def test_card_is_one_file_with_only_the_access_it_needs(uri: str) -> None:
    card = _read(uri)
    assert card.mime_type == "text/html;profile=mcp-app"
    assert not re.search(r"<script[^>]+src=|<link[^>]+stylesheet", card.text)
    # React and the MCP Apps SDK take up about 400 KB of this.
    assert len(card.text) < 600_000
    permissions, csp = ACCESS[uri]
    assert card.meta["ui"]["permissions"] == permissions
    assert card.meta["ui"]["csp"] == csp


def test_rebuilt_card_is_served_without_a_restart(tmp_path, monkeypatch) -> None:
    resource = next(
        r
        for r in server.mcp._resource_manager.list_resources()
        if str(r.uri) == TTS_PLAYER_URI
    )
    assert resource.path == cards._STATIC / "tts-player.html"
    rebuilt = tmp_path / "tts-player.html"
    monkeypatch.setattr(resource, "path", rebuilt)
    for html in ("<p>one</p>", "<p>two</p>"):
        rebuilt.write_text(html)
        assert _read(TTS_PLAYER_URI).text == html


def test_every_card_tool_gives_each_card_its_own_id() -> None:
    """Without an ID, Codex shows only the last of a turn's cards from the same tool."""
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools if "ui/resourceUri" in (t.meta or {})} == cards.CARD_TOOLS

    voice = Voice(
        id="voice_abc",
        access="public",
        created_at=datetime.now(timezone.utc),
        description="",
        is_owner=False,
        language="en",
        locales=[],
        name="Skylar",
        status="active",
        tagline="",
        visibility="all",
    )

    async def run():
        async with Client(server.mcp) as client:
            return [await client.call_tool("get_voice", {"voice_id": "voice_abc"}) for _ in range(2)]

    with patch("cartesia_mcp.mcp_app.client", MagicMock()) as api:
        api.voices.get.return_value = voice
        results = asyncio.run(run())
    assert not results[0].is_error, results[0].content
    assert len({result.meta["openai/widgetSessionId"] for result in results}) == 2
