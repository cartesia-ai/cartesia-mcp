"""Hosted clients upload a local file, then pass its upload_id."""

from __future__ import annotations

import asyncio
import json
import logging
import shlex
import shutil
import subprocess
import threading
import typing
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from conftest import Api
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult

import cartesia_mcp.agents as agents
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
            **kwargs,
        }
    )


@pytest.mark.parametrize(
    ("purpose", "files_purpose"),
    [("voice_clone", "voice-clone"), ("transcription", "original-audio-clip")],
)
def test_create_file_upload_returns_a_runnable_command(
    api: Api, purpose: typing.Any, files_purpose: str
) -> None:
    api.on(
        "POST",
        "/uploads",
        {"id": "up_1", "file_id": "file_1", "multipart_upload_token": TOKEN},
        201,
    )

    result = server.create_file_upload("it's $(me).WAV", 1024, purpose)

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
        "-g",
        "--fail-with-body",
        "-sS",
        "-T",
        "<ABSOLUTE_PATH>",
        "-H",
        f"Authorization: Bearer {TOKEN}",
        url,
    ]


@pytest.mark.skipif(shutil.which("curl") is None, reason="needs curl")
@pytest.mark.parametrize(
    "name", ["it's me.wav", "take [final].wav", "take {a}.wav", "take [1-3] {a,b}.wav"]
)
def test_upload_command_sends_files_with_special_names(
    api: Api, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    received: list[tuple[str, str | None, bytes]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_PUT(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((self.path, self.headers["Authorization"], body))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    api.on(
        "POST",
        "/uploads",
        {"id": "up_1", "file_id": "file_1", "multipart_upload_token": TOKEN},
        201,
    )
    source = tmp_path / name
    source.write_bytes(b"audio")
    with HTTPServer(("127.0.0.1", 0), Handler) as files:
        threading.Thread(target=files.serve_forever, daemon=True).start()
        monkeypatch.setenv(
            "CARTESIA_FILES_BASE_URL", f"http://127.0.0.1:{files.server_port}"
        )
        command = server.create_file_upload(name, 5, "voice_clone")["upload_command"]
        argv = [
            str(source) if arg == "<ABSOLUTE_PATH>" else arg
            for arg in shlex.split(command)
        ]
        # -q and --noproxy keep the developer's own curl setup out of the test.
        argv[1:1] = ["-q", "--noproxy", "*"]
        result = subprocess.run(argv, capture_output=True, text=True, timeout=20)
        files.shutdown()

    assert result.returncode == 0, result.stderr
    assert received == [("/uploads/up_1/parts/1", f"Bearer {TOKEN}", b"audio")]


@pytest.mark.parametrize(
    ("filename", "size", "purpose", "message"),
    [
        ("/Users/me/clip.wav", 1, "voice_clone", "without its folder"),
        ("C:\\clips\\clip.wav", 1, "voice_clone", "without its folder"),
        ("clip.aiff", 1, "voice_clone", "Unsupported file format"),
        ("clip", 1, "transcription", "Unsupported file format"),
        ("faq.pdf", 1, "transcription", "Unsupported file format"),
        ("clip.wav", 1, "knowledge_base_document", "Unsupported file format"),
        ("id_ed25519", 1, "knowledge_base_document", "Unsupported file format"),
        ("clip.wav", MAX_UPLOAD_BYTES["voice_clone"] + 1, "voice_clone", "16.7 MB limit"),
        ("clip.wav", 100_000_001, "transcription", "100.0 MB limit"),
        ("faq.pdf", 20_000_001, "knowledge_base_document", "20.0 MB limit"),
        ("faq.HTML", 5_000_001, "knowledge_base_document", "5.0 MB limit"),
        ("faq.csv", 1_000_001, "knowledge_base_document", "1.0 MB limit"),
    ],
)
def test_create_file_upload_rejects_files_the_tools_cannot_use(
    api: Api, filename: str, size: int, purpose: typing.Any, message: str
) -> None:
    with pytest.raises(ToolError, match=message):
        server.create_file_upload(filename, size, purpose)
    assert api.requests == []


def test_create_file_upload_is_hosted_only(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    def names() -> set[str]:
        return {tool.name for tool in asyncio.run(server.mcp.list_tools())}

    assert "create_file_upload" not in names()
    monkeypatch.setattr(
        "cartesia_mcp.tool_visibility.hosted_mode_configured", lambda: True
    )
    assert "create_file_upload" in names()

    monkeypatch.setattr(server, "_is_hosted", False)
    with pytest.raises(ToolError, match="file_path"):
        server.create_file_upload("clip.wav", 1, "voice_clone")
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


@pytest.mark.parametrize("duration_ms", [900, 4_900, 90_000, None])
def test_clip_length_is_left_to_the_clone_api(
    api: Api, duration_ms: int | None
) -> None:
    _uploaded(api, 1024, duration_ms=duration_ms)
    assert _clone(upload_id="up_1").id == "voice_1"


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


def test_local_path_on_hosted_points_to_create_file_upload() -> None:
    with pytest.raises(ToolError, match="create_file_upload") as clone:
        _clone(file_path="/Users/me/clip.wav")
    assert "play.cartesia.ai/voices/create/clone" in str(clone.value)
    with pytest.raises(ToolError, match="create_file_upload") as transcribe:
        server.speech_to_text(file_path="/Users/me/clip.wav")
    assert "voices/create/clone" not in str(transcribe.value)


def test_agents_without_network_access_are_told_to_stop() -> None:
    [tool] = [
        tool
        for tool in server.mcp._tool_manager.list_tools()
        if tool.name == "create_file_upload"
    ]
    assert "no network access" in tool.description
    assert "do not retry" in tool.description
    assert "https://play.cartesia.ai/voices/create/clone" in tool.description
    assert "https://play.cartesia.ai/knowledge-base" in tool.description


def _uploaded_document(api: Api, purpose: str = "knowledge_base_document") -> None:
    api.on(
        "GET",
        f"{UPLOAD}/status",
        {"id": "up_1", "parts": [{"part_number": 1, "size": 1024}]},
    )
    api.on("POST", f"{UPLOAD}/complete", {"id": "file_1", "purpose": purpose}, 201)
    api.on("POST", "/agents/documents/bulk", [{"id": "kbdoc_1", "content": ""}])


def test_create_file_upload_for_a_document(api: Api) -> None:
    api.on(
        "POST",
        "/uploads",
        {"id": "up_1", "file_id": "file_1", "multipart_upload_token": TOKEN},
        201,
    )
    server.create_file_upload("FAQ.PDF", 1024, "knowledge_base_document")
    assert json.loads(api.last.content) == {
        "filename": "FAQ.PDF",
        "purpose": "knowledge_base_document",
        "content_type": "application/pdf",
    }


def test_uploaded_document_is_completed_then_created(api: Api) -> None:
    _uploaded_document(api)
    agents.create_knowledge_documents(
        [{"upload_id": " up_1 ", "name": "FAQ", "folder_id": "kbfldr_1"}]
    )
    assert _called(api) == [
        "GET /uploads/up_1/status",
        "POST /uploads/up_1/complete",
        "POST /agents/documents/bulk",
    ]
    assert json.loads(api.last.content) == {
        "documents": [{"name": "FAQ", "folder_id": "kbfldr_1", "file_id": "file_1"}]
    }


def test_document_needs_an_upload_made_for_documents(api: Api) -> None:
    _uploaded_document(api, purpose="voice-clone")
    with pytest.raises(ToolError, match='purpose="knowledge_base_document"'):
        agents.create_knowledge_documents([{"upload_id": "up_1"}])
    assert "POST /agents/documents/bulk" not in _called(api)


def test_document_upload_id_excludes_other_sources(api: Api) -> None:
    with pytest.raises(ValueError, match="exactly one of"):
        agents.create_knowledge_documents([{"upload_id": "up_1", "content": "x"}])
    assert api.requests == []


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
        result = asyncio.run(server.mcp.call_tool("create_file_upload", arguments))
    assert isinstance(result, CallToolResult) and TOKEN in str(result)
    assert TOKEN not in caplog.text
    assert "secret-name" not in caplog.text
