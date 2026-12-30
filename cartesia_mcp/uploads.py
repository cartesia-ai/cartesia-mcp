"""Audio uploads from a user's computer to Cartesia cloud storage.

Hosted MCP cannot read the user's files, and audio does not fit in a tool call.
``create_file_upload`` returns a command the agent runs to send one file straight to
the files service. The tool that uses the audio then completes the upload.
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

UploadPurpose = typing.Literal["voice_clone", "transcription"]

CONTENT_TYPES = {
    "flac": "audio/flac",
    "m4a": "audio/mp4",
    "mp3": "audio/mpeg",
    "mpga": "audio/mpeg",
    "oga": "audio/ogg",
    "ogg": "audio/ogg",
    "wav": "audio/wav",
    "webm": "audio/webm",
}
MAX_UPLOAD_BYTES: dict[UploadPurpose, int] = {
    # The clone endpoint limits the whole request to 16 MiB, so leave room for
    # the other fields.
    "voice_clone": 16 * 1024 * 1024 - 64 * 1024,
    "transcription": 100_000_000,
}
_FILES_PURPOSES: dict[UploadPurpose, str] = {
    "voice_clone": "voice-clone",
    "transcription": "original-audio-clip",
}
MIN_CLONE_CLIP_MS = 5_000
# Set by the files service.
_UPLOAD_TOKEN_LIFETIME = datetime.timedelta(hours=6)
_PATH_PLACEHOLDER = "<ABSOLUTE_PATH>"


def _format_mb(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB"


def _too_large_error(size: int, limit: int) -> ToolError:
    return ToolError(
        f"The file is {_format_mb(size)}, over the {_format_mb(limit)} limit. "
        "Call create_file_upload again with a shorter or compressed version."
    )


def create_audio_upload(
    client: Cartesia,
    *,
    filename: str,
    size_bytes: int,
    purpose: UploadPurpose,
) -> CreateFileUploadResult:
    if "/" in filename or "\\" in filename:
        raise ToolError("Pass only the file's name as filename, without its folder.")
    content_type = CONTENT_TYPES.get(PurePosixPath(filename).suffix.lstrip(".").lower())
    if content_type is None:
        raise ToolError(
            f"Unsupported audio format. Use one of: {', '.join(CONTENT_TYPES)}."
        )
    if size_bytes > MAX_UPLOAD_BYTES[purpose]:
        raise _too_large_error(size_bytes, MAX_UPLOAD_BYTES[purpose])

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
        "upload_command": (
            f'curl --fail-with-body -sS -T "{_PATH_PLACEHOLDER}" '
            f"-H {shlex.quote(f'Authorization: {authorization}')} {shlex.quote(url)}"
        ),
        "method": "PUT",
        "url": url,
        "headers": {"Authorization": authorization},
        "expires_at": expires_at.isoformat(timespec="seconds"),
    }


def complete_audio_upload(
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
            "No audio has been received for this upload. Run the upload_command from "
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
    duration_ms = file.get("duration_ms")
    if (
        purpose == "voice_clone"
        and duration_ms is not None
        and duration_ms < MIN_CLONE_CLIP_MS
    ):
        raise ToolError(
            f"The clip is {duration_ms / 1000:.1f} seconds long. Voice cloning needs at "
            "least 5 seconds, and 10 or more is better. Call create_file_upload again with a "
            "longer recording."
        )
    return file["id"]
