"""
HTTP helpers for Cartesia endpoints not generated on the Python SDK.

`get_usage_credits` must be called with a client authenticated using an admin API key
(`CARTESIA_ADMIN_API_KEY`); standard API keys are rejected on `/usage/*`.

Files helpers call the Cartesia files service (override with `CARTESIA_FILES_BASE_URL`).
"""

from __future__ import annotations

import contextlib
import os
import typing
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from cartesia import Cartesia, Stream
from cartesia._utils import path_template

from cartesia_mcp.config import env_or_none

UsageInterval = typing.Literal["day", "week", "month"]
UsageCreditsGroupBy = typing.Literal["capability", "model", "voice", "api_key"]
DownloadFormat = typing.Literal["playback"]

DEFAULT_FILES_BASE_URL = "https://files.cartesia.ai"
DEFAULT_DOWNLOAD_LINK_LIFETIME_HOURS = 24
CARTESIA_FILE_ID_HEADER = "cartesia-file-id"
DOWNLOAD_CHUNK_BYTES = 1024 * 1024


def files_base_url() -> str:
    return env_or_none("CARTESIA_FILES_BASE_URL", os.environ) or DEFAULT_FILES_BASE_URL


def _files_url(path: str) -> str:
    return f"{files_base_url().rstrip('/')}{path}"


def file_id_from_response_headers(headers: typing.Mapping[str, str]) -> typing.Optional[str]:
    for key, value in headers.items():
        if key.lower() == CARTESIA_FILE_ID_HEADER:
            stripped = value.strip()
            return stripped or None
    return None


def with_download_format(url: str, format: typing.Optional[DownloadFormat]) -> str:
    if format is None:
        return url
    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["format"] = format
    return urlunparse(parsed._replace(query=urlencode(query)))


def get_usage_credits(
    client: Cartesia,
    *,
    start_ts: typing.Optional[str] = None,
    end_ts: typing.Optional[str] = None,
    interval: typing.Optional[UsageInterval] = None,
    api_key_id: typing.Optional[str] = None,
    group_by: typing.Optional[UsageCreditsGroupBy] = None,
) -> dict[str, typing.Any]:
    params: dict[str, str] = {}
    if start_ts is not None:
        params["start_ts"] = start_ts
    if end_ts is not None:
        params["end_ts"] = end_ts
    if interval is not None:
        params["interval"] = interval
    if api_key_id is not None:
        params["api_key_id"] = api_key_id
    if group_by is not None:
        params["group_by"] = group_by
    return client.get(
        "/usage/credits",
        cast_to=dict[str, typing.Any],
        options={"params": params},
    )


def get_file_info(client: Cartesia, file_id: str) -> dict[str, typing.Any]:
    return client.get(
        _files_url(path_template("/files/{file_id}/info", file_id=file_id)),
        cast_to=dict[str, typing.Any],
    )


@contextlib.contextmanager
def stream_file(
    client: Cartesia,
    file_id: str,
    *,
    format: typing.Optional[DownloadFormat] = None,
) -> typing.Iterator[typing.Iterator[bytes]]:
    """Yield a cloud file's content in chunks.

    Files can be larger than the server's memory, so there is deliberately no
    helper that returns the whole content as bytes.
    """
    params: dict[str, str] = {}
    if format is not None:
        params["format"] = format
    response = client.get(
        _files_url(path_template("/files/{file_id}/download", file_id=file_id)),
        cast_to=httpx.Response,
        options={"params": params},
        stream=True,
        stream_cls=Stream[httpx.Response],
    )
    # With stream=True the SDK hands back the unread httpx.Response for this cast_to.
    response = typing.cast(httpx.Response, response)
    try:
        yield response.iter_bytes(DOWNLOAD_CHUNK_BYTES)
    finally:
        response.close()


ModelCapability = typing.Literal["tts", "stt"]


def list_models(
    client: Cartesia,
    *,
    capability: typing.Optional[ModelCapability] = None,
) -> dict[str, typing.Any]:
    """GET /models — public Sonic (TTS) and Ink (STT) catalog."""
    params: dict[str, str] = {}
    if capability is not None:
        params["capability"] = capability
    return client.get(
        "/models",
        cast_to=dict[str, typing.Any],
        options={"params": params},
    )


def list_agent_models(client: Cartesia) -> dict[str, typing.Any]:
    """GET /v1/agents/models — Managed Agents LLM catalog.

    The catalog is small, but a page boundary must not silently truncate IDs
    coding agents use when creating or updating agents: follow next_page until
    the server reports the end.
    """
    models: list[dict[str, typing.Any]] = []
    cursor: typing.Optional[str] = None
    while True:
        params: dict[str, str] = {"limit": "100"}
        if cursor is not None:
            params["starting_after"] = cursor
        page = client.get(
            "/v1/agents/models",
            cast_to=dict[str, typing.Any],
            options={"params": params},
        )
        page_data = page.get("data")
        if isinstance(page_data, list):
            models.extend(item for item in page_data if isinstance(item, dict))
        if not page.get("has_more"):
            break
        next_page = page.get("next_page")
        if not isinstance(next_page, str) or not next_page:
            break
        cursor = next_page
    return {"data": models}


def upload_file(
    client: Cartesia,
    *,
    filename: str,
    content: bytes,
    purpose: str,
) -> dict[str, typing.Any]:
    """POST /files as multipart. `purpose` selects how the file may be used."""
    return client.post(
        _files_url("/files"),
        cast_to=dict[str, typing.Any],
        body={"purpose": purpose},
        files={"file": (filename, content)},
        options={"headers": {"Content-Type": "multipart/form-data"}},
    )


def create_upload(
    client: Cartesia,
    *,
    filename: str,
    purpose: str,
    content_type: str,
) -> dict[str, typing.Any]:
    """POST /uploads. The response's token can only send this upload's parts."""
    return client.post(
        _files_url("/uploads"),
        cast_to=dict[str, typing.Any],
        body={"filename": filename, "purpose": purpose, "content_type": content_type},
    )


def upload_part_url(upload_id: str, part_number: int) -> str:
    return _files_url(
        path_template(
            "/uploads/{upload_id}/parts/{part_number}",
            upload_id=upload_id,
            part_number=part_number,
        )
    )


def get_upload_status(client: Cartesia, upload_id: str) -> dict[str, typing.Any]:
    return client.get(
        _files_url(path_template("/uploads/{upload_id}/status", upload_id=upload_id)),
        cast_to=dict[str, typing.Any],
    )


def complete_upload(client: Cartesia, upload_id: str) -> dict[str, typing.Any]:
    """POST /uploads/{id}/complete: assemble the file and return its info."""
    return client.post(
        _files_url(path_template("/uploads/{upload_id}/complete", upload_id=upload_id)),
        cast_to=dict[str, typing.Any],
    )


def abort_upload(client: Cartesia, upload_id: str) -> None:
    client.delete(
        _files_url(path_template("/uploads/{upload_id}", upload_id=upload_id)),
        cast_to=dict[str, typing.Any],
    )


def create_file_download_link(
    client: Cartesia,
    file_id: str,
    *,
    lifetime_hours: int = DEFAULT_DOWNLOAD_LINK_LIFETIME_HOURS,
) -> str:
    payload = client.post(
        _files_url("/links"),
        cast_to=dict[str, typing.Any],
        body={"file_id": file_id, "lifetime": f"{lifetime_hours}h"},
    )
    url = payload.get("url")
    if not isinstance(url, str) or not url.strip():
        raise RuntimeError("files API did not return a download link URL")
    return url


def get_whoami(client: Cartesia) -> dict[str, typing.Any]:
    """GET /whoami: the organization and API key the connection authenticates with."""
    return client.get("/whoami", cast_to=dict[str, typing.Any])
