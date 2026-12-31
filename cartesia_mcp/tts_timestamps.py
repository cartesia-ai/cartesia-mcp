"""`text_to_speech` with word timestamps: generate over SSE, then save like `/tts/bytes`.

`/tts/bytes` returns no timestamps and SSE does not save, so the timestamped path
streams raw PCM, wraps it, and uploads it as a `tts_generation` file itself.
"""

from __future__ import annotations

import io
import typing
import wave

from cartesia import Cartesia
from mcp.server.mcpserver.exceptions import ToolError

from cartesia_mcp import extra_api

# SSE streams raw PCM only; 16-bit is what a WAV header here can describe.
TIMESTAMP_ENCODING = "pcm_s16le"
TIMESTAMP_CONTAINERS = ("wav", "raw")


class WordTimestamp(typing.TypedDict):
    word: str
    start: float
    end: float


def check_timestamp_format(output_format: typing.Mapping[str, typing.Any]) -> None:
    """Reject formats the SSE path can't produce, before spending any credits."""
    container = output_format.get("container")
    encoding = output_format.get("encoding")
    if container not in TIMESTAMP_CONTAINERS or encoding != TIMESTAMP_ENCODING:
        raise ToolError(
            "`word_timestamps` needs `output_format` with container `wav` or `raw` "
            f"and encoding `{TIMESTAMP_ENCODING}`."
        )


def pcm16_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    """Wrap mono 16-bit little-endian PCM in a WAV container."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(sample_rate)
        out.writeframes(pcm)
    return buffer.getvalue()


def words_from_timestamps(
    words: typing.Sequence[str],
    starts: typing.Sequence[float],
    ends: typing.Sequence[float],
) -> list[WordTimestamp]:
    """Zip the API's parallel arrays, dropping blanks and malformed spans."""
    out: list[WordTimestamp] = []
    for word, start, end in zip(words, starts, ends):
        text = str(word).strip()
        start_f, end_f = float(start), float(end)
        if text and end_f >= start_f:
            out.append(WordTimestamp(word=text, start=start_f, end=end_f))
    return out


def generate_with_word_timestamps(
    client: Cartesia,
    tts_kwargs: typing.Mapping[str, typing.Any],
) -> tuple[bytes, list[WordTimestamp]]:
    """Run `tts_kwargs` (the `/tts/bytes` arguments) over SSE; return audio in the requested container."""
    output_format = tts_kwargs["output_format"]
    sample_rate = int(output_format["sample_rate"])
    sse_kwargs = {key: value for key, value in tts_kwargs.items() if key != "save"}
    sse_kwargs["output_format"] = {
        "container": "raw",
        "encoding": TIMESTAMP_ENCODING,
        "sample_rate": sample_rate,
    }
    sse_kwargs["add_timestamps"] = True

    pcm = bytearray()
    words: list[WordTimestamp] = []
    for event in client.tts.generate_sse(**sse_kwargs):
        if event.type == "chunk":
            pcm.extend(event.audio or b"")
        elif event.type == "timestamps":
            stamps = event.word_timestamps
            words.extend(words_from_timestamps(stamps.words, stamps.start, stamps.end))
        elif event.type == "error":
            raise ToolError(event.message or event.title or "Speech generation failed")
        elif event.type == "done":
            break
    if not pcm:
        raise ToolError("Speech generation returned no audio")
    audio = bytes(pcm)
    if output_format["container"] == "wav":
        audio = pcm16_to_wav(audio, sample_rate)
    return audio, words


def save_generation(client: Cartesia, audio: bytes, container: str) -> str:
    """Store audio as a `tts_generation` file, as `/tts/bytes` does with `save`; return its id."""
    uploaded = extra_api.upload_file(
        client,
        filename=f"text_to_speech.{container}",
        content=audio,
        purpose="tts_generation",
    )
    file_id = uploaded.get("id")
    if not isinstance(file_id, str) or not file_id:
        raise RuntimeError("files API did not return an id for the saved generation")
    return file_id
