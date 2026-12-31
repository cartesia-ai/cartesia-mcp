"""Inline card that previews the voice from `get_voice`.

It generates audio with `text_to_speech`, using `word_timestamps` to follow each
word and `save=false` to get the audio in the result instead of a saved file.
"""

from __future__ import annotations

from mcp.server.apps import Apps, ResourceCsp, ResourcePermissions

from cartesia_mcp.cards import add_card

VOICE_PREVIEW_URI = "ui://cartesia/voice-preview.html"


def add_voice_preview(apps: Apps) -> None:
    add_card(
        apps,
        VOICE_PREVIEW_URI,
        name="cartesia-voice-preview",
        title="Cartesia Voice Preview",
        description="Inline preview for get_voice: hear the voice and try your own text.",
        # The audio arrives in tool results, so the card contacts no other site.
        csp=ResourceCsp(),
        permissions=ResourcePermissions(clipboard_write={}),
        prefers_border=True,
    )
