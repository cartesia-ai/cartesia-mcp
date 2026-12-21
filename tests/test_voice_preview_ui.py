"""MCP App binding and the app-only `preview_voice` tool behind the get_voice card."""

from __future__ import annotations

import asyncio
import base64
import io
import re
import wave
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from mcp.client import Client

import cartesia_mcp.server as server
from cartesia_mcp.voice_preview import (
    VOICE_PREVIEW_URI,
    load_voice_preview_html,
    pcm16_to_wav,
    sniff_audio_mime,
    words_from_timestamps,
)


def test_voice_preview_html_is_self_contained() -> None:
    html = load_voice_preview_html()
    assert "Cartesia Voice Preview" in html
    assert "preview_voice" in html
    assert not re.search(r"<script[^>]+src=", html)
    assert "unpkg.com" not in html
    assert not re.search(r"""\bfrom\s*["']https?://""", html)


def test_get_voice_advertises_the_preview_card() -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    meta = tools["get_voice"].meta or {}
    assert meta["ui"]["resourceUri"] == VOICE_PREVIEW_URI
    assert meta["ui/resourceUri"] == VOICE_PREVIEW_URI


def test_preview_voice_is_app_only() -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    ui = (tools["preview_voice"].meta or {})["ui"]
    assert ui == {"resourceUri": VOICE_PREVIEW_URI, "visibility": ["app"]}


def test_voice_preview_resource_needs_no_network() -> None:
    resources = asyncio.run(server.mcp.list_resources())
    card = next(r for r in resources if str(r.uri) == VOICE_PREVIEW_URI)
    assert card.mime_type == "text/html;profile=mcp-app"
    # Audio arrives as data URLs, so the iframe gets no connect or resource domains.
    assert "csp" not in (card.meta or {}).get("ui", {})


def test_pcm16_to_wav_round_trips() -> None:
    pcm = b"\x01\x00\x02\x00" * 10
    with wave.open(io.BytesIO(pcm16_to_wav(pcm, 24000))) as clip:
        assert clip.getframerate() == 24000
        assert clip.getnchannels() == 1
        assert clip.getsampwidth() == 2
        assert clip.readframes(clip.getnframes()) == pcm


def test_words_from_timestamps_drops_blanks_and_bad_spans() -> None:
    assert words_from_timestamps(["Hi", " ", "there", "x"], [0, 0.2, 0.3, 0.9], [0.2, 0.3, 0.6, 0.5]) == [
        {"word": "Hi", "start": 0.0, "end": 0.2},
        {"word": "there", "start": 0.3, "end": 0.6},
    ]


@pytest.mark.parametrize(
    ("audio", "content_type", "expected"),
    [
        (b"RIFF....", None, "audio/wav"),
        (b"ID3....", None, "audio/mpeg"),
        (b"OggS....", "application/octet-stream", "audio/ogg"),
        (b"????", "audio/mpeg; charset=binary", "audio/mpeg"),
    ],
)
def test_sniff_audio_mime(audio: bytes, content_type: str | None, expected: str) -> None:
    assert sniff_audio_mime(audio, content_type) == expected


def _call(name: str, args: dict) -> dict:
    async def run() -> dict:
        async with Client(server.mcp) as client:  # type: ignore[arg-type]
            result = await client.call_tool(name, args)
        assert not result.is_error, result.content
        assert result.structured_content is not None
        return result.structured_content

    return asyncio.run(run())


@patch("cartesia_mcp.mcp_app.client")
def test_preview_voice_generates_wav_with_word_timestamps(mock_client: MagicMock) -> None:
    mock_client.tts.generate_sse.return_value = iter(
        [
            SimpleNamespace(type="chunk", audio=b"\x00\x00" * 8),
            SimpleNamespace(
                type="timestamps",
                word_timestamps=SimpleNamespace(words=["Hello", "there"], start=[0.0, 0.3], end=[0.25, 0.6]),
            ),
            SimpleNamespace(type="chunk", audio=b"\x01\x00" * 8),
            SimpleNamespace(type="done"),
        ]
    )

    result = _call(
        "preview_voice",
        {
            "voice_id": "voice_abc",
            "transcript": "Hello there",
            "sample_rate": 24000,
            "locale": "en-GB",
            "normalization": "off",
            "speed": 1.2,
            "emotion": "excited",
            "pronunciation_dict_id": "pdict_1",
        },
    )

    kwargs = mock_client.tts.generate_sse.call_args.kwargs
    assert kwargs["add_timestamps"] is True
    assert kwargs["output_format"] == {"container": "raw", "encoding": "pcm_s16le", "sample_rate": 24000}
    assert kwargs["locale"] == "en-GB"
    assert kwargs["normalization"] == "off"
    assert kwargs["pronunciation_dict_id"] == "pdict_1"
    assert kwargs["generation_config"] == {"speed": 1.2, "emotion": "excited"}
    assert "language" not in kwargs

    assert result["source"] == "generated"
    assert result["mime_type"] == "audio/wav"
    assert result["words"] == [
        {"word": "Hello", "start": 0.0, "end": 0.25},
        {"word": "there", "start": 0.3, "end": 0.6},
    ]
    with wave.open(io.BytesIO(base64.b64decode(result["audio_base64"]))) as clip:
        assert clip.getframerate() == 24000
        assert clip.getnframes() == 16


@patch("cartesia_mcp.mcp_app.client")
def test_preview_voice_returns_stored_preview_with_transcribed_words(mock_client: MagicMock) -> None:
    mock_client.voices.get.return_value = SimpleNamespace(
        preview_file_url="https://api.cartesia.ai/voices/voice_abc/preview", language="en"
    )
    mock_client.get.return_value = SimpleNamespace(content=b"ID3audio", headers={"content-type": "audio/mpeg"})
    mock_client.stt.transcribe.return_value = SimpleNamespace(
        text=" Hi there. ",
        words=[SimpleNamespace(word="Hi", start=0.0, end=0.2), SimpleNamespace(word="there.", start=0.25, end=0.6)],
    )

    result = _call("preview_voice", {"voice_id": "voice_abc"})

    assert mock_client.voices.get.call_args.kwargs["expand"] == ["preview_file_url"]
    assert mock_client.stt.transcribe.call_args.kwargs["timestamp_granularities"] == ["word"]
    assert result["source"] == "preview"
    assert result["mime_type"] == "audio/mpeg"
    assert base64.b64decode(result["audio_base64"]) == b"ID3audio"
    assert result["transcript"] == "Hi there."
    assert [w["word"] for w in result["words"]] == ["Hi", "there."]
    mock_client.tts.generate_sse.assert_not_called()


@patch("cartesia_mcp.mcp_app.client")
def test_stored_preview_still_plays_when_transcription_fails(mock_client: MagicMock) -> None:
    mock_client.voices.get.return_value = SimpleNamespace(preview_file_url="https://x/p.wav", language="en")
    mock_client.get.return_value = SimpleNamespace(content=b"RIFFaudio", headers={})
    mock_client.stt.transcribe.side_effect = RuntimeError("stt down")

    result = _call("preview_voice", {"voice_id": "voice_abc"})

    assert result["mime_type"] == "audio/wav"
    assert result["words"] == []
    assert "transcript" not in result


@patch("cartesia_mcp.mcp_app.client")
def test_voice_without_stored_preview_is_a_tool_error(mock_client: MagicMock) -> None:
    mock_client.voices.get.return_value = SimpleNamespace(preview_file_url=None, language="en")

    async def run():
        async with Client(server.mcp) as client:  # type: ignore[arg-type]
            return await client.call_tool("preview_voice", {"voice_id": "voice_abc"})

    result = asyncio.run(run())
    assert result.is_error
    assert "no stored preview" in result.content[0].text


@patch("cartesia_mcp.mcp_app.client")
def test_preview_voice_rejects_long_text(mock_client: MagicMock) -> None:
    async def run():
        async with Client(server.mcp) as client:  # type: ignore[arg-type]
            return await client.call_tool("preview_voice", {"voice_id": "v", "transcript": "x" * 501})

    assert asyncio.run(run()).is_error
    mock_client.tts.generate_sse.assert_not_called()
