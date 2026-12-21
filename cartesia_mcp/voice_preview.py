"""Inline MCP App that previews a voice from `get_voice`.

The UI plays audio from data URLs returned by the app-only `preview_voice` tool,
so it never needs network access from the sandboxed iframe and never holds a
link that can expire.
"""

from __future__ import annotations

import base64
import io
import typing
import wave
from importlib import resources
from pathlib import Path

from mcp.server.apps import Apps, ResourcePermissions

VOICE_PREVIEW_URI = "ui://cartesia/voice-preview.html"

# Keeps a generated clip, base64-encoded, well under typical tool-result limits.
MAX_PREVIEW_TRANSCRIPT_CHARS = 500
PREVIEW_SAMPLE_RATES = (8000, 16000, 22050, 24000, 44100, 48000)
DEFAULT_PREVIEW_SAMPLE_RATE = 44100


class PreviewWord(typing.TypedDict):
    word: str
    start: float
    end: float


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
        description="Inline preview for get_voice: play the voice and try your own text.",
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


def preview_voice_ui_meta() -> dict[str, typing.Any]:
    """`preview_voice` is called by the preview UI, not by the model."""
    return {"ui": {"resourceUri": VOICE_PREVIEW_URI, "visibility": ["app"]}}


def pcm16_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    """Wrap mono 16-bit little-endian PCM in a WAV container."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(pcm)
    return buffer.getvalue()


def audio_payload(audio: bytes, mime_type: str) -> dict[str, str]:
    return {
        "audio_base64": base64.b64encode(audio).decode("ascii"),
        "mime_type": mime_type,
    }


def words_from_timestamps(
    words: typing.Sequence[str],
    starts: typing.Sequence[float],
    ends: typing.Sequence[float],
) -> list[PreviewWord]:
    """Zip the API's parallel arrays, dropping blanks and malformed spans."""
    out: list[PreviewWord] = []
    for word, start, end in zip(words, starts, ends):
        text = str(word).strip()
        if not text:
            continue
        start_f, end_f = float(start), float(end)
        if end_f < start_f:
            continue
        out.append(PreviewWord(word=text, start=start_f, end=end_f))
    return out


def sniff_audio_mime(audio: bytes, content_type: typing.Optional[str]) -> str:
    """MIME type for a voice's stored preview file."""
    if content_type:
        base = content_type.split(";", 1)[0].strip().lower()
        if base.startswith("audio/"):
            return base
    if audio[:4] == b"RIFF":
        return "audio/wav"
    if audio[:3] == b"ID3" or audio[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    if audio[:4] == b"OggS":
        return "audio/ogg"
    if audio[:4] == b"fLaC":
        return "audio/flac"
    return "audio/mpeg"
