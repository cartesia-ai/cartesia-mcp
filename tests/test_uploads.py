"""Hosted clients upload a local recording, then pass its upload_id."""

from __future__ import annotations

import asyncio
import json
import logging
import shlex
import typing
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import Api
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult

import cartesia_mcp.server as server
from cartesia_mcp.uploads import MAX_UPLOAD_BYTES

FILES = "/files/file_1"
UPLOAD = "/uploads/up_1"
TOKEN = "upt_1.key.abc-_1"


@pytest.fixture(autouse=True)
def hosted(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(server, "_is_hosted", True)
    monkeypatch.setattr(server, "OUTPUT_DIRECTORY", str(tmp_path))
    monkeypatch.setattr(server, "resolve_api_credential", lambda: "sk_test")
    monkeypatch.setenv("CARTESIA_FILES_BASE_URL", "https://files.test")


def _uploaded(api: Api, *sizes: int, duration_ms: int | None = 12_000) -> None:
    parts = [{"part_number": n, "size": size} for n, size in enumerate(sizes, 1)]
    api.on("GET", f"{UPLOAD}/status", {"id": "up_1", "parts": parts})
    api.on(
        "POST", f"{UPLOAD}/complete", {"id": "file_1", "duration_ms": duration_ms}, 201
    )
    # File info can still describe the upload as unfinished just after it completes.
    api.on(
        "GET", f"{FILES}/info", {"filename": "me.wav", "status": "processing", "size": 0}
    )
    api.on("GET", f"{FILES}/download", "audio")
    api.on("POST", "/voices/clone", {"id": "voice_1", "name": "Me"})
    api.on("POST", "/stt", {"type": "transcript", "text": "hello"})


def _called(api: Api) -> list[str]:
    return [f"{request.method} {request.url.path}" for request in api.requests]


def _clone(**kwargs: typing.Any) -> typing.Any:
    return server.clone_voice(
        **{
            "name": "Me",
            "language": "en",
            "mode": "similarity",
            "speaker_consent_confirmed": True,
            **kwargs,
        }
    )


@pytest.mark.parametrize(
    ("purpose", "files_purpose"),
    [("voice_clone", "voice-clone"), ("transcription", "original-audio-clip")],
)
def test_create_upload_returns_a_runnable_command(
    api: Api, purpose: typing.Any, files_purpose: str
) -> None:
    api.on(
        "POST",
        "/uploads",
        {"id": "up_1", "file_id": "file_1", "multipart_upload_token": TOKEN},
        201,
    )

    result = server.create_upload("it's $(me).WAV", 1024, purpose)

    assert json.loads(api.last.content) == {
        "filename": "it's $(me).WAV",
        "purpose": files_purpose,
        "content_type": "audio/wav",
    }
    assert result["upload_id"] == "up_1"
    assert result["file_id"] == "file_1"
    url = "https://files.test/uploads/up_1/parts/1"
    assert (result["method"], result["url"]) == ("PUT", url)
    assert result["headers"] == {"Authorization": f"Bearer {TOKEN}"}
    # The caller's filename never reaches the shell.
    assert shlex.split(result["upload_command"]) == [
        "curl",
        "--fail-with-body",
        "-sS",
        "-T",
        "<ABSOLUTE_PATH>",
        "-H",
        f"Authorization: Bearer {TOKEN}",
        url,
    ]


@pytest.mark.parametrize(
    ("filename", "size", "purpose", "message"),
    [
        ("/Users/me/clip.wav", 1, "voice_clone", "without its folder"),
        ("C:\\clips\\clip.wav", 1, "voice_clone", "without its folder"),
        ("clip.aiff", 1, "voice_clone", "Unsupported audio format"),
        ("clip", 1, "transcription", "Unsupported audio format"),
        ("clip.wav", MAX_UPLOAD_BYTES["voice_clone"] + 1, "voice_clone", "16.7 MB limit"),
        ("clip.wav", 100_000_001, "transcription", "100.0 MB limit"),
    ],
)
def test_create_upload_rejects_files_the_tools_cannot_use(
    api: Api, filename: str, size: int, purpose: typing.Any, message: str
) -> None:
    with pytest.raises(ToolError, match=message):
        server.create_upload(filename, size, purpose)
    assert api.requests == []


def test_create_upload_is_hosted_only(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    def names() -> set[str]:
        return {tool.name for tool in asyncio.run(server.mcp.list_tools())}

    assert "create_upload" not in names()
    monkeypatch.setattr(
        "cartesia_mcp.tool_visibility.hosted_mode_configured", lambda: True
    )
    assert "create_upload" in names()

    monkeypatch.setattr(server, "_is_hosted", False)
    with pytest.raises(ToolError, match="file_path"):
        server.create_upload("clip.wav", 1, "voice_clone")
    assert api.requests == []


@pytest.mark.parametrize(
    ("use", "endpoint"),
    [
        (lambda: _clone(upload_id=" up_1 "), "POST /voices/clone"),
        (lambda: server.speech_to_text(upload_id="up_1"), "POST /stt"),
    ],
)
def test_upload_is_completed_then_used(
    api: Api, tmp_path: Path, use: Callable[[], object], endpoint: str
) -> None:
    _uploaded(api, 1024)
    use()
    assert _called(api) == [
        "GET /uploads/up_1/status",
        "POST /uploads/up_1/complete",
        "GET /files/file_1/info",
        "GET /files/file_1/download",
        endpoint,
    ]
    assert not [path for path in tmp_path.rglob("*") if path.is_file()]


def test_upload_can_be_retried_after_a_later_failure(api: Api) -> None:
    _uploaded(api, 1024)
    api.on("POST", "/voices/clone", {"message": "try later"}, 500)
    with pytest.raises(Exception, match="try later"):
        _clone(upload_id="up_1")
    api.on("POST", "/voices/clone", {"id": "voice_1", "name": "Me"})
    assert _clone(upload_id="up_1").id == "voice_1"


@pytest.mark.parametrize("duration_ms", [5_000, 90_000, None])
def test_clone_accepts_long_enough_or_unmeasured_clips(
    api: Api, duration_ms: int | None
) -> None:
    _uploaded(api, 1024, duration_ms=duration_ms)
    assert _clone(upload_id="up_1").id == "voice_1"


def test_short_clip_is_rejected_for_cloning_only(api: Api) -> None:
    _uploaded(api, 1024, duration_ms=4_900)
    with pytest.raises(ToolError, match=r"4\.9 seconds long"):
        _clone(upload_id="up_1")
    assert "POST /voices/clone" not in _called(api)
    assert server.speech_to_text(upload_id="up_1").text == "hello"


def test_nothing_uploaded_yet(api: Api) -> None:
    _uploaded(api)
    with pytest.raises(ToolError, match="retry with the same upload_id"):
        _clone(upload_id="up_1")
    assert _called(api) == ["GET /uploads/up_1/status"]


def test_unknown_upload(api: Api) -> None:
    with pytest.raises(ToolError, match="not found or has expired"):
        server.speech_to_text(upload_id="up_1")


@pytest.mark.parametrize(
    ("sizes", "aborted"),
    [((MAX_UPLOAD_BYTES["voice_clone"], 1), False), ((100_000_001,), True)],
)
def test_real_size_is_checked_before_completing(
    api: Api, sizes: tuple[int, ...], aborted: bool
) -> None:
    _uploaded(api, *sizes)
    with pytest.raises(ToolError, match="16.7 MB limit"):
        _clone(upload_id="up_1")
    assert "POST /uploads/up_1/complete" not in _called(api)
    assert ("DELETE /uploads/up_1" in _called(api)) is aborted


@pytest.mark.parametrize("other", [{"file_id": "file_1"}, {"file_path": "/tmp/me.wav"}])
def test_upload_id_excludes_other_inputs(api: Api, other: dict[str, str]) -> None:
    with pytest.raises(ToolError, match="only one of"):
        _clone(upload_id="up_1", **other)
    assert api.requests == []


def test_file_id_of_an_unfinished_upload(api: Api) -> None:
    api.on("GET", f"{FILES}/info", {"filename": "me.wav", "status": "processing"})
    with pytest.raises(ToolError, match="Pass the upload_id"):
        _clone(file_id="file_1")


def test_local_path_on_hosted_points_to_create_upload() -> None:
    with pytest.raises(ToolError, match="create_upload") as clone:
        _clone(file_path="/Users/me/clip.wav")
    assert "play.cartesia.ai/voices/create/clone" in str(clone.value)
    with pytest.raises(ToolError, match="create_upload") as transcribe:
        server.speech_to_text(file_path="/Users/me/clip.wav")
    assert "voices/create/clone" not in str(transcribe.value)


def test_clone_needs_confirmed_consent(api: Api) -> None:
    _uploaded(api, 1024)
    with pytest.raises(ToolError, match="speaker's consent"):
        _clone(upload_id="up_1", speaker_consent_confirmed=False)
    assert api.requests == []

    schema = next(
        tool.input_schema
        for tool in asyncio.run(server.mcp.list_tools())
        if tool.name == "clone_voice"
    )
    assert "speaker_consent_confirmed" in schema["required"]


def test_logs_leave_out_the_token_and_filename(
    api: Api, caplog: pytest.LogCaptureFixture
) -> None:
    api.on(
        "POST",
        "/uploads",
        {"id": "up_1", "file_id": "file_1", "multipart_upload_token": TOKEN},
        201,
    )
    arguments = {"filename": "secret-name.wav", "size_bytes": 1, "purpose": "voice_clone"}
    with caplog.at_level(logging.INFO):
        result = asyncio.run(server.mcp.call_tool("create_upload", arguments))
    assert isinstance(result, CallToolResult) and TOKEN in str(result)
    assert TOKEN not in caplog.text
    assert "secret-name" not in caplog.text
