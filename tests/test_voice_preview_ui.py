"""get_voice preview card, and `text_to_speech(word_timestamps=true)` that it plays."""

from __future__ import annotations

import asyncio
import base64
import io
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from mcp.client import Client
from mcp.client.extension import advertise

import cartesia_mcp.server as server
from cartesia_mcp.tts_timestamps import pcm16_to_wav, words_from_timestamps
from cartesia_mcp.voice_preview import VOICE_PREVIEW_URI

WAV_S16 = {"container": "wav", "encoding": "pcm_s16le", "sample_rate": 24000}
APPS_EXTENSION = advertise("io.modelcontextprotocol/ui", {"mimeTypes": ["text/html;profile=mcp-app"]})


def test_get_voice_advertises_the_preview_card() -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    meta = tools["get_voice"].meta or {}
    assert meta["ui"]["resourceUri"] == VOICE_PREVIEW_URI
    assert meta["ui/resourceUri"] == VOICE_PREVIEW_URI
    # The card reuses text_to_speech; there is no separate preview tool.
    assert "preview_voice" not in tools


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


def _sse_events() -> list[SimpleNamespace]:
    return [
        SimpleNamespace(type="chunk", audio=b"\x00\x00" * 8),
        SimpleNamespace(
            type="timestamps",
            word_timestamps=SimpleNamespace(words=["Hello", "there"], start=[0.0, 0.3], end=[0.25, 0.6]),
        ),
        SimpleNamespace(type="chunk", audio=b"\x01\x00" * 8),
        SimpleNamespace(type="done"),
    ]


def _tts(args: dict, *, apps: bool = False) -> tuple[bool, dict, str]:
    async def run():
        extensions = [APPS_EXTENSION] if apps else None
        async with Client(server.mcp, extensions=extensions) as client:  # type: ignore[arg-type]
            return await client.call_tool("text_to_speech", args)

    result = asyncio.run(run())
    text = result.content[0].text if result.content else ""
    return bool(result.is_error), result.structured_content or {}, text


@patch("cartesia_mcp.server.extra_api.create_file_download_link", return_value="https://files.cartesia.ai/l/abc")
@patch("cartesia_mcp.mcp_app.client")
def test_word_timestamps_generate_over_sse_and_save(
    mock_client: MagicMock, _link: MagicMock, tmp_path: Path
) -> None:
    mock_client.tts.generate_sse.return_value = iter(_sse_events())
    mock_client.post.return_value = {"id": "file_new", "purpose": "tts_generation"}

    is_error, result, text = _tts(
        {
            "transcript": "Hello there",
            "voice_id": "voice_abc",
            "output_format": WAV_S16,
            "language": "es",
            "accent": "mexican",
            "speed": 1.2,
            "word_timestamps": True,
            # The local server also keeps a copy; keep it out of the repo.
            "output_path": str(tmp_path / "clip.wav"),
        }
    )

    assert not is_error, text
    mock_client.tts.generate.assert_not_called()
    kwargs = mock_client.tts.generate_sse.call_args.kwargs
    assert kwargs["add_timestamps"] is True
    assert kwargs["output_format"] == {"container": "raw", "encoding": "pcm_s16le", "sample_rate": 24000}
    assert kwargs["language"] == "es"
    assert kwargs["extra_body"] == {"accent": "mexican"}
    assert kwargs["generation_config"] == {"speed": 1.2}
    assert "save" not in kwargs

    # SSE doesn't save, so the WAV is uploaded as a tts_generation file.
    upload = mock_client.post.call_args.kwargs
    assert upload["body"] == {"purpose": "tts_generation"}
    filename, content = upload["files"]["file"]
    assert filename == "text_to_speech.wav"
    with wave.open(io.BytesIO(content)) as clip:
        assert clip.getframerate() == 24000
        assert clip.getnframes() == 16

    assert result["file_id"] == "file_new"
    assert result["download_url"] == "https://files.cartesia.ai/l/abc"
    assert result["words"] == [
        {"word": "Hello", "start": 0.0, "end": 0.25},
        {"word": "there", "start": 0.3, "end": 0.6},
    ]


@patch("cartesia_mcp.mcp_app.client")
def test_word_timestamps_without_save_writes_raw_pcm_locally(mock_client: MagicMock, tmp_path: Path) -> None:
    mock_client.tts.generate_sse.return_value = iter(_sse_events())
    out = tmp_path / "clip.raw"

    is_error, result, text = _tts(
        {
            "transcript": "Hello there",
            "voice_id": "voice_abc",
            "output_format": {**WAV_S16, "container": "raw"},
            "word_timestamps": True,
            "save": False,
            "output_path": str(out),
        }
    )

    assert not is_error, text
    mock_client.post.assert_not_called()
    assert out.read_bytes() == b"\x00\x00" * 8 + b"\x01\x00" * 8
    assert [w["word"] for w in result["words"]] == ["Hello", "there"]


@patch("cartesia_mcp.mcp_app.client")
def test_word_timestamps_reject_formats_sse_cannot_make(mock_client: MagicMock) -> None:
    is_error, _, text = _tts(
        {
            "transcript": "Hello",
            "voice_id": "voice_abc",
            "output_format": {"container": "mp3", "sample_rate": 44100, "bit_rate": 128000},
            "word_timestamps": True,
        }
    )

    assert is_error
    assert "word_timestamps" in text
    mock_client.tts.generate_sse.assert_not_called()
    mock_client.tts.generate.assert_not_called()


@patch("cartesia_mcp.mcp_app.client")
def test_sse_error_event_is_a_tool_error(mock_client: MagicMock) -> None:
    mock_client.tts.generate_sse.return_value = iter(
        [SimpleNamespace(type="error", message="Model credits limit reached", title="Payment required")]
    )

    is_error, _, text = _tts(
        {"transcript": "Hello", "voice_id": "voice_abc", "output_format": WAV_S16, "word_timestamps": True}
    )

    assert is_error
    assert "credits limit" in text
    mock_client.post.assert_not_called()


@patch("cartesia_mcp.mcp_app.client")
def test_default_path_is_unchanged(mock_client: MagicMock, tmp_path: Path) -> None:
    mock_client.tts.generate.return_value = MagicMock(read=lambda: b"audio", headers={})

    is_error, result, text = _tts(
        {
            "transcript": "Hello",
            "voice_id": "voice_abc",
            "output_format": WAV_S16,
            "save": False,
            "output_path": str(tmp_path / "clip.wav"),
        }
    )

    assert not is_error, text
    mock_client.tts.generate_sse.assert_not_called()
    assert result.get("words") is None


@pytest.mark.parametrize("apps", [True, False])
@patch("cartesia_mcp.server._write_audio_output", return_value="/tmp/clip.wav")
@patch("cartesia_mcp.mcp_app.client")
def test_card_gets_audio_the_model_never_sees(
    mock_client: MagicMock, write: MagicMock, apps: bool
) -> None:
    """Some apps show the card without reporting support, so it gets its audio either way."""
    mock_client.tts.generate_sse.return_value = iter(_sse_events())

    async def run():
        async with Client(server.mcp, extensions=[APPS_EXTENSION] if apps else None) as client:
            return await client.call_tool(
                "text_to_speech",
                {
                    "transcript": "Hello there",
                    "voice_id": "voice_abc",
                    "output_format": WAV_S16,
                    "word_timestamps": True,
                    "save": False,
                },
            )

    result = asyncio.run(run())

    assert not result.is_error, result.content
    mock_client.post.assert_not_called()  # no upload
    assert write.called == (not apps)
    audio = result.meta["audio"]
    with wave.open(io.BytesIO(base64.b64decode(audio))) as clip:
        assert clip.getframerate() == 24000
        assert clip.getnframes() == 16
    assert [w["word"] for w in result.structured_content["words"]] == ["Hello", "there"]
    assert audio not in result.content[0].text
    assert audio not in str(result.structured_content)


@patch("cartesia_mcp.mcp_app.client")
def test_plain_unsaved_audio_is_written_to_disk(mock_client: MagicMock, tmp_path: Path) -> None:
    mock_client.tts.generate.return_value = MagicMock(read=lambda: b"audio", headers={})

    is_error, result, text = _tts(
        {
            "transcript": "Hello",
            "voice_id": "voice_abc",
            "output_format": WAV_S16,
            "save": False,
            "output_path": str(tmp_path / "clip.wav"),
        },
        apps=True,
    )

    assert not is_error, text
    assert result["file_path"]
