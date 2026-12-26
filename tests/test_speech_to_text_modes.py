from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import cartesia_mcp.server as server


def test_resolve_stt_model_defaults() -> None:
    assert server._resolve_stt_model("batch", None) == "ink-whisper"
    assert server._resolve_stt_model("stream", None) == "ink-2"


def test_resolve_stt_model_override() -> None:
    assert server._resolve_stt_model("batch", "ink-2") == "ink-2"


@patch("cartesia_mcp.mcp_app.client")
def test_speech_to_text_batch_uses_transcribe(
    mock_client: MagicMock,
    tmp_path: Path,
) -> None:
    mock_client.stt.transcribe.return_value = MagicMock(text="hello")
    sample = tmp_path / "sample.mp3"
    sample.write_bytes(b"audio")

    with patch("builtins.open", mock_open(read_data=b"audio")):
        result = server.speech_to_text(str(sample), mode="batch", language="en")

    assert result.text == "hello"
    mock_client.stt.transcribe.assert_called_once()
    kwargs = mock_client.stt.transcribe.call_args.kwargs
    assert kwargs["model"] == "ink-whisper"
    assert kwargs["language"] == "en"


@patch("cartesia_mcp.mcp_app.client")
@patch("cartesia_mcp.server.iter_stt_audio_chunks")
def test_speech_to_text_stream_uses_auto_finalize_websocket(
    mock_iter_chunks: MagicMock,
    mock_client: MagicMock,
    tmp_path: Path,
) -> None:
    mock_iter_chunks.return_value = ("pcm_s16le", 44100, iter([b"chunk"]))
    mock_connection = MagicMock()
    mock_connection.__enter__.return_value = mock_connection
    mock_connection.__exit__.return_value = False
    mock_connection.__iter__.return_value = iter(
        [MagicMock(type="turn.end", transcript="hello world")]
    )
    mock_ws_manager = MagicMock()
    mock_ws_manager.__enter__.return_value = mock_connection
    mock_ws_manager.__exit__.return_value = False
    mock_client.stt.auto_finalize.websocket.return_value = mock_ws_manager
    sample = tmp_path / "sample.wav"
    sample.write_bytes(b"audio")

    result = server.speech_to_text(str(sample), mode="stream")

    assert result.text == "hello world"
    mock_client.stt.auto_finalize.websocket.assert_called_once()
    mock_connection.send_raw.assert_called_once_with(b"chunk")
    mock_connection.send.assert_called_once_with({"type": "close"})


def test_raw_pcm_chunks_preserve_sample_boundaries(tmp_path: Path) -> None:
    path = tmp_path / "speech.pcm"
    audio = bytes(range(256)) * 20
    path.write_bytes(audio)

    _, _, chunks = server.iter_stt_audio_chunks(
        str(path), encoding="pcm_s16le", sample_rate=11025
    )
    parts = list(chunks)
    assert len(parts) > 1
    assert all(len(part) % 2 == 0 for part in parts)
    assert b"".join(parts) == audio
