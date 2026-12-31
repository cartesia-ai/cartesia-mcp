"""Inline card that plays `text_to_speech` results."""

from __future__ import annotations

from mcp.server.apps import Apps, ResourceCsp, ResourcePermissions

from cartesia_mcp.cards import add_card

TTS_PLAYER_URI = "ui://cartesia/tts-player.html"

# Where `download_url` links point. Keep in sync with storage.
_AUDIO_ORIGINS = ["https://files.cartesia.ai"]


def add_tts_player(apps: Apps) -> None:
    add_card(
        apps,
        TTS_PLAYER_URI,
        name="cartesia-tts-player",
        title="Cartesia TTS Player",
        description="Inline player for text_to_speech results.",
        csp=ResourceCsp(resource_domains=_AUDIO_ORIGINS, connect_domains=_AUDIO_ORIGINS),
        permissions=ResourcePermissions(clipboard_write={}),
        prefers_border=True,
    )
