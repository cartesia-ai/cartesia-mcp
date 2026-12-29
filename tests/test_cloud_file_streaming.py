"""Cloud files can be larger than server memory: never buffer them, and cap hosted copies."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from cartesia import APIStatusError, Cartesia
from mcp.server.mcpserver.exceptions import ToolError

import cartesia_mcp.server as server

CHUNK = b"x" * 1024


class Body(httpx.SyncByteStream):
    """Response body that records how far it was read."""

    def __init__(self, chunks: int, *, fail_after: int | None = None) -> None:
        self.chunks = chunks
        self.fail_after = fail_after
        self.sent = 0
        self.closed = False

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(self.chunks):
            if self.sent == self.fail_after:
                raise httpx.ReadError("connection reset")
            self.sent += 1
            yield CHUNK

    def close(self) -> None:
        self.closed = True


class Files:
    """Fake files service holding one file."""

    def __init__(self) -> None:
        self.info: dict[str, object] = {"id": "file_abc", "filename": "clip.pcm"}
        self.body = Body(4)
        self.link_status = 200
        self.transcribe_status = 200
        self.uploaded = b""
        self.paths: list[str] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.paths.append(request.url.path)
        if request.url.path.endswith("/info"):
            return httpx.Response(200, json=self.info)
        if request.url.path.endswith("/download"):
            return httpx.Response(200, stream=self.body)
        if request.url.path == "/links":
            return httpx.Response(
                self.link_status, json={"url": "https://files.test/link/link_abc"}
            )
        if request.url.path == "/stt":
            self.uploaded = request.read()
            return httpx.Response(
                self.transcribe_status, json={"type": "transcript", "text": "hello"}
            )
        return httpx.Response(404)


@pytest.fixture
def files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Files]:
    fake = Files()
    sdk = Cartesia(
        api_key="sk_test",
        base_url="https://api.test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(fake.handle)),
    )
    monkeypatch.setenv("CARTESIA_FILES_BASE_URL", "https://files.test")
    monkeypatch.setenv("MAX_CLOUD_FILE_BYTES", str(len(CHUNK) * 10))
    monkeypatch.setattr(server, "OUTPUT_DIRECTORY", str(tmp_path))
    monkeypatch.setattr(server, "_is_hosted", True)
    monkeypatch.setattr(server, "resolve_api_credential", lambda: "sk_test")
    with patch("cartesia_mcp.mcp_app.client", sdk):
        yield fake


def _files_under(path: Path) -> list[Path]:
    return [child for child in path.rglob("*") if child.is_file()]


def test_hosted_download_returns_link_without_fetching(files: Files, tmp_path: Path) -> None:
    files.info["size"] = 5 * 1024**3

    result = server.download_file("file_abc", format="playback")

    assert result == {
        "file_id": "file_abc",
        "filename": "clip.wav",
        "download_url": "https://files.test/link/link_abc?format=playback",
    }
    assert files.paths == ["/files/file_abc/info", "/links"]
    assert _files_under(tmp_path) == []


def test_hosted_download_reports_link_failure(files: Files) -> None:
    files.link_status = 403
    with pytest.raises(APIStatusError):
        server.download_file("file_abc")
    assert "/files/file_abc/download" not in files.paths


def test_local_download_streams_to_disk_without_a_limit(
    files: Files, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server, "_is_hosted", False)
    files.body = Body(20)
    files.info["size"] = 20 * len(CHUNK)

    result = server.download_file("file_abc")

    assert Path(result["file_path"]).read_bytes() == CHUNK * 20
    assert files.body.closed


def test_download_writes_before_the_body_is_fully_read(
    files: Files, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(server.extra_api, "DOWNLOAD_CHUNK_BYTES", len(CHUNK))
    sent_at_first_chunk: list[int] = []

    def save(_directory: str, *, chunks: Iterator[bytes], **_kwargs: object) -> Path:
        next(chunks)
        sent_at_first_chunk.append(files.body.sent)
        return Path("/tmp/clip.pcm")

    monkeypatch.setattr(server, "save_downloaded_file", save)
    server._cloud_file_on_disk("file_abc")

    assert sent_at_first_chunk[0] < files.body.chunks
    assert files.body.closed


def test_oversized_input_is_rejected_before_download(files: Files) -> None:
    files.info["size"] = len(CHUNK) * 10 + 1
    with pytest.raises(ToolError, match="limit"):
        server.speech_to_text(file_id="file_abc")
    assert files.paths == ["/files/file_abc/info"]


@pytest.mark.parametrize("size", [None, 1])
def test_limit_applies_when_reported_size_is_wrong(
    files: Files, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, size: int | None
) -> None:
    monkeypatch.setattr(server.extra_api, "DOWNLOAD_CHUNK_BYTES", len(CHUNK))
    files.info["size"] = size
    files.body = Body(1000)

    with pytest.raises(ToolError, match="limit"):
        server.speech_to_text(file_id="file_abc")

    assert files.body.sent < 20
    assert files.body.closed
    assert _files_under(tmp_path) == []


def test_interrupted_download_leaves_no_file(files: Files, tmp_path: Path) -> None:
    files.body = Body(4, fail_after=2)
    with pytest.raises(ToolError, match="interrupted"):
        server.speech_to_text(file_id="file_abc")
    assert _files_under(tmp_path) == []


@pytest.mark.parametrize("status", [200, 400])
def test_hosted_input_copy_is_deleted_after_use(
    files: Files, tmp_path: Path, status: int
) -> None:
    files.transcribe_status = status
    if status == 200:
        assert server.speech_to_text(file_id="file_abc").text == "hello"
    else:
        with pytest.raises(APIStatusError):
            server.speech_to_text(file_id="file_abc")
    assert CHUNK * 4 in files.uploaded
    assert _files_under(tmp_path) == []
