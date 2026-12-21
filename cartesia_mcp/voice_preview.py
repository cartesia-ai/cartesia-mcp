"""Inline MCP App that previews a voice from `get_voice`.

The card fetches no audio up front. Play calls `text_to_speech` with
`word_timestamps`, then plays its `download_url` and highlights each word.
"""

from __future__ import annotations

import typing
from importlib import resources
from pathlib import Path

from mcp.server.apps import Apps, ResourceCsp, ResourcePermissions

from cartesia_mcp.tts_player import AUDIO_ORIGINS

VOICE_PREVIEW_URI = "ui://cartesia/voice-preview.html"


def load_voice_preview_html() -> str:
    """Return the bundled voice preview HTML from package data."""
    try:
        return (
            resources.files("cartesia_mcp")
            .joinpath("static/voice-preview.html")
            .read_text(encoding="utf-8")
        )
    except (FileNotFoundError, TypeError, OSError):
        path = Path(__file__).resolve().parent / "static" / "voice-preview.html"
        return path.read_text(encoding="utf-8")


def add_voice_preview_resource(apps: Apps) -> None:
    """Serve the voice preview UI on an existing Apps extension."""
    apps.add_html_resource(
        VOICE_PREVIEW_URI,
        load_voice_preview_html(),
        name="cartesia-voice-preview",
        title="Cartesia Voice Preview",
        description="Inline preview for get_voice: hear the voice and try your own text.",
        # Same storage host as the TTS player: the card plays `download_url` links.
        csp=ResourceCsp(
            resource_domains=[*AUDIO_ORIGINS],
            connect_domains=[*AUDIO_ORIGINS],
        ),
        permissions=ResourcePermissions(clipboard_write={}),
        prefers_border=True,
    )


def get_voice_ui_meta() -> dict[str, typing.Any]:
    """Tool `_meta` that binds `get_voice` to the preview resource."""
    return {
        "ui": {"resourceUri": VOICE_PREVIEW_URI},
        # Legacy key for older hosts.
        "ui/resourceUri": VOICE_PREVIEW_URI,
    }
