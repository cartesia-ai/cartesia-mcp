"""`localize_voice` sends only the fields the pinned API version accepts."""

from __future__ import annotations

import asyncio
import json

import pytest

import cartesia_mcp.server as server

LOCALIZE_ARGS = {
    "voice_id": "voice-id",
    "name": "Localized",
    "description": "A localized voice",
    "accent": "mexican",
}


@pytest.mark.parametrize(
    "extra",
    [
        {},
        # Clients holding the old tool schema still send these; the API rejects them.
        {"language": "es", "original_speaker_gender": "male", "dialect": None},
    ],
)
def test_localize_voice_sends_only_accent(api, extra) -> None:
    api.on(
        "POST",
        "/voices/localize",
        {
            "id": "new-voice",
            "name": "Localized",
            "description": "A localized voice",
            "language": "es",
            "created_at": "2026-01-01T00:00:00Z",
            "user_id": "user",
            "is_public": False,
        },
    )

    asyncio.run(server.mcp.call_tool("localize_voice", LOCALIZE_ARGS | extra))

    assert json.loads(api.last.content) == LOCALIZE_ARGS


def test_localize_voice_schema_has_no_rejected_fields() -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    schema = tools["localize_voice"].input_schema
    assert set(schema["properties"]) == set(LOCALIZE_ARGS)
    assert set(schema["required"]) == set(LOCALIZE_ARGS)


def test_clone_and_localize_prompt_uses_accent_only() -> None:
    text = server.clone_and_localize("file_abc", "My voice", "Spanish")
    assert "is_localizable" in text
    assert "language=" not in text
