"""get_voice preview card, and `text_to_speech(word_timestamps=true)` that it plays."""

from __future__ import annotations

import asyncio
import base64
import io
import re
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from mcp.client import Client
from mcp.client.extension import advertise

import cartesia_mcp.server as server
from cartesia_mcp.tts_timestamps import pcm16_to_wav, words_from_timestamps
from cartesia_mcp.voice_preview import VOICE_PREVIEW_URI, load_voice_preview_html

WAV_S16 = {"container": "wav", "encoding": "pcm_s16le", "sample_rate": 24000}
APPS_EXTENSION = advertise("io.modelcontextprotocol/ui", {"mimeTypes": ["text/html;profile=mcp-app"]})


def test_voice_preview_html_is_self_contained() -> None:
    html = load_voice_preview_html()
    assert "Cartesia Voice Preview" in html
    assert "word_timestamps" in html
    assert not re.search(r"<script[^>]+src=", html)
    assert "unpkg.com" not in html
    assert not re.search(r"""\bfrom\s*["']https?://""", html)


def test_get_voice_advertises_the_preview_card() -> None:
    tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
    meta = tools["get_voice"].meta or {}
    assert meta["ui"]["resourceUri"] == VOICE_PREVIEW_URI
    assert meta["ui/resourceUri"] == VOICE_PREVIEW_URI
    # The card reuses text_to_speech; there is no separate preview tool.
    assert "preview_voice" not in tools


def test_voice_preview_resource_allows_cartesia_audio_links() -> None:
    resources = asyncio.run(server.mcp.list_resources())
    card = next(r for r in resources if str(r.uri) == VOICE_PREVIEW_URI)
    assert card.mime_type == "text/html;profile=mcp-app"
    csp = (card.meta or {}).get("ui", {}).get("csp", {})
    assert csp.get("resourceDomains") == ["https://files.cartesia.ai"]
    assert csp.get("connectDomains") == ["https://files.cartesia.ai"]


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


@patch("cartesia_mcp.server._try_create_download_link", return_value="https://files.cartesia.ai/l/abc")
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


@patch("cartesia_mcp.server._write_audio_output")
@patch("cartesia_mcp.mcp_app.client")
def test_card_request_returns_inline_audio_without_saving(mock_client: MagicMock, write: MagicMock) -> None:
    """The get_voice card asks for timestamps with save=false: audio inline, nothing stored."""
    mock_client.tts.generate_sse.return_value = iter(_sse_events())

    is_error, result, text = _tts(
        {
            "transcript": "Hello there",
            "voice_id": "voice_abc",
            "output_format": WAV_S16,
            "word_timestamps": True,
            "save": False,
        },
        apps=True,
    )

    assert not is_error, text
    mock_client.post.assert_not_called()  # no upload
    write.assert_not_called()  # no file on disk
    assert result["mime_type"] == "audio/wav"
    with wave.open(io.BytesIO(base64.b64decode(result["audio_base64"]))) as clip:
        assert clip.getframerate() == 24000
        assert clip.getnframes() == 16
    assert [w["word"] for w in result["words"]] == ["Hello", "there"]
    assert result.get("file_id") is None
    assert result.get("file_path") is None


@patch("cartesia_mcp.mcp_app.client")
def test_inline_audio_needs_word_timestamps(mock_client: MagicMock, tmp_path: Path) -> None:
    """A plain save=false call from an Apps client keeps its usual shape: no base64."""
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
    assert result.get("audio_base64") is None
    assert result["file_path"]
