"""File uploads from a user's computer to Cartesia cloud storage.

Hosted MCP cannot read the user's files, and most do not fit in a tool call.
``create_file_upload`` returns a command the agent runs to send one file straight to
the files service. The tool that uses the file then completes the upload.
"""

from __future__ import annotations

import contextlib
import datetime
import shlex
import typing
from pathlib import PurePosixPath

from cartesia import APIConnectionError, APIStatusError, Cartesia, NotFoundError
from mcp.server.mcpserver.exceptions import ToolError

from cartesia_mcp import extra_api
from cartesia_mcp.custom_types import CreateFileUploadResult

UploadPurpose = typing.Literal[
    "voice_clone", "transcription", "knowledge_base_document"
]

AUDIO_CONTENT_TYPES = {
    "flac": "audio/flac",
    "m4a": "audio/mp4",
    "mp3": "audio/mpeg",
    "mpga": "audio/mpeg",
    "oga": "audio/ogg",
    "ogg": "audio/ogg",
    "wav": "audio/wav",
    "webm": "audio/webm",
}
DOCUMENT_CONTENT_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html",
    "md": "text/markdown",
    "csv": "text/csv",
    "txt": "text/plain",
    "json": "application/json",
    "yaml": "application/yaml",
    "yml": "application/yaml",
    "xml": "application/xml",
    "tsv": "text/tab-separated-values",
    "log": "text/plain",
}
_CONTENT_TYPES: dict[UploadPurpose, dict[str, str]] = {
    "voice_clone": AUDIO_CONTENT_TYPES,
    "transcription": AUDIO_CONTENT_TYPES,
    "knowledge_base_document": DOCUMENT_CONTENT_TYPES,
}
_MAX_DOCUMENT_BYTES = {"pdf": 20_000_000, "docx": 20_000_000, "html": 5_000_000}
_MAX_TEXT_DOCUMENT_BYTES = 1_000_000
MAX_UPLOAD_BYTES: dict[UploadPurpose, int] = {
    # The clone endpoint limits the whole request to 16 MiB, so leave room for
    # the other fields.
    "voice_clone": 16 * 1024 * 1024 - 64 * 1024,
    "transcription": 100_000_000,
    "knowledge_base_document": max(_MAX_DOCUMENT_BYTES.values()),
}
_FILES_PURPOSES: dict[UploadPurpose, str] = {
    "voice_clone": "voice-clone",
    "transcription": "original-audio-clip",
    "knowledge_base_document": "knowledge_base_document",
}
# Set by the files service.
_UPLOAD_TOKEN_LIFETIME = datetime.timedelta(hours=6)
_PATH_PLACEHOLDER = "<ABSOLUTE_PATH>"


def max_document_bytes(extension: str) -> int:
    return _MAX_DOCUMENT_BYTES.get(extension, _MAX_TEXT_DOCUMENT_BYTES)


def _format_mb(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB"


def _too_large_error(size: int, limit: int) -> ToolError:
    return ToolError(
        f"The file is {_format_mb(size)}, over the {_format_mb(limit)} limit. "
        "Call create_file_upload again with a smaller file."
    )


def start_file_upload(
    client: Cartesia,
    *,
    filename: str,
    size_bytes: int,
    purpose: UploadPurpose,
) -> CreateFileUploadResult:
    if "/" in filename or "\\" in filename:
        raise ToolError("Pass only the file's name as filename, without its folder.")
    content_types = _CONTENT_TYPES[purpose]
    extension = PurePosixPath(filename).suffix.lstrip(".").lower()
    content_type = content_types.get(extension)
    if content_type is None:
        raise ToolError(
            f"Unsupported file format for {purpose}. Use one of: {', '.join(content_types)}."
        )
    limit = MAX_UPLOAD_BYTES[purpose]
    if purpose == "knowledge_base_document":
        limit = max_document_bytes(extension)
    if size_bytes > limit:
        raise _too_large_error(size_bytes, limit)

    upload = extra_api.create_upload(
        client,
        filename=filename,
        purpose=_FILES_PURPOSES[purpose],
        content_type=content_type,
    )
    url = extra_api.upload_part_url(upload["id"], 1)
    authorization = f"Bearer {upload['multipart_upload_token']}"
    expires_at = datetime.datetime.now(datetime.timezone.utc) + _UPLOAD_TOKEN_LIFETIME
    return {
        "upload_id": upload["id"],
        "file_id": upload["file_id"],
        # -g: without it, curl expands [] and {} in the file's path.
        "upload_command": (
            f'curl -g --fail-with-body -sS -T "{_PATH_PLACEHOLDER}" '
            f"-H {shlex.quote(f'Authorization: {authorization}')} {shlex.quote(url)}"
        ),
        "method": "PUT",
        "url": url,
        "headers": {"Authorization": authorization},
        "expires_at": expires_at.isoformat(timespec="seconds"),
    }


def complete_file_upload(
    client: Cartesia, upload_id: str, *, purpose: UploadPurpose
) -> str:
    """Check and complete an upload. Returns its ``file_id``.

    Completing twice is safe, so a tool call that fails later can be retried
    with the same ``upload_id``.
    """
    try:
        status = extra_api.get_upload_status(client, upload_id)
    except NotFoundError as exc:
        raise ToolError(
            "This upload_id was not found or has expired. If the upload was already "
            "used, pass its file_id instead. Otherwise call create_file_upload again."
        ) from exc

    parts = status["parts"]
    if not parts:
        raise ToolError(
            "No file has been received for this upload. Run the upload_command from "
            "create_file_upload, check that it succeeds, then retry with the same upload_id."
        )
    size = sum(part["size"] for part in parts)
    limit = MAX_UPLOAD_BYTES[purpose]
    if size > limit:
        if size > max(MAX_UPLOAD_BYTES.values()):
            with contextlib.suppress(APIStatusError, APIConnectionError):
                extra_api.abort_upload(client, upload_id)
        raise _too_large_error(size, limit)

    file = extra_api.complete_upload(client, upload_id)
    # Documents can only be made from files uploaded for that purpose.
    if (
        purpose == "knowledge_base_document"
        and file.get("purpose") != _FILES_PURPOSES[purpose]
    ):
        raise ToolError(
            "This file was uploaded for a different purpose. Call create_file_upload "
            f'again with purpose="{purpose}".'
        )
    return file["id"]
