"""
Cartesia MCP Server
"""

import argparse
import base64
import contextlib
import json
import logging
import os
import typing
from pathlib import Path

import httpx
from cartesia import APIConnectionError, APIStatusError, NotFoundError, omit
from cartesia.types import (
    AttachVoiceAccent,
    GenderPresentation,
    GenerationConfigParam,
    ListAccentsResponse,
    OutputFormatContainer,
    STTEncoding,
    STTTranscribeResponse,
    SupportedLanguage,
    Voice,
    VoiceAccent,
    VoiceMetadata,
)
from cartesia.types.stt_transcribe_response import Word as SttWord
from cartesia.types.tts_generate_params import OutputFormat
from mcp.server.apps import client_supports_apps
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent
from pydantic import Field

from cartesia_mcp import (
    agents,  # noqa: F401 -- registers the Managed Agents tools
    extra_api,
    mcp_app,
    skills,  # noqa: F401 -- registers the skill tools
)
from cartesia_mcp.api_version import CARTESIA_VERSION
from cartesia_mcp.branding import PLAYGROUND_URL
from cartesia_mcp.cards import card_meta
from cartesia_mcp.client_headers import get_package_version
from cartesia_mcp.clients import get_admin_client
from cartesia_mcp.constants import DEFAULT_MODEL_ID
from cartesia_mcp.credentials import (
    get_mcp_oauth_bearer,
    resolve_admin_api_credential,
    resolve_api_credential,
)
from cartesia_mcp.custom_types import (
    CreateFileUploadResult,
    DeletePronunciationDictResult,
    DeleteVoiceResult,
    DownloadedFileResult,
    GeneratedAudioResult,
    ListPronunciationDictsResult,
    ListVoicesResult,
    PronunciationDictItemParams,
)
from cartesia_mcp.extra_api import (
    DownloadFormat,
    ModelCapability,
    UsageCreditsGroupBy,
    UsageInterval,
)
from cartesia_mcp.hosted import (
    feedback_url,
    hosted_enabled,
    internal_secret,
    run_hosted,
)
from cartesia_mcp.mcp_app import (
    CARTESIA_API_KEY,
    OUTPUT_DIRECTORY,
    _additive_tool,
    _api_client,
    _destructive_tool,
    _is_hosted,
    _read_only_tool,
    _require_admin_client,
    mcp,
)
from cartesia_mcp.mcp_session_guard import report_upstream_error
from cartesia_mcp.tts_player import TTS_PLAYER_URI
from cartesia_mcp.tts_timestamps import (
    check_timestamp_format,
    generate_with_word_timestamps,
    save_generation,
)
from cartesia_mcp.uploads import (
    UploadPurpose,
    complete_file_upload,
    start_file_upload,
)
from cartesia_mcp.utils import (
    cloud_file_too_large_error,
    coerce_null_voice_locales,
    create_output_file,
    cursor_page_to_result,
    iter_stt_audio_chunks,
    max_cloud_file_bytes,
    resolve_local_download_filename,
    save_downloaded_file,
    start_output_directory_cleanup,
    tenant_output_dirname,
    voice_list_page_to_result,
)
from cartesia_mcp.voice_preview import VOICE_PREVIEW_URI

logger = logging.getLogger("cartesia_mcp.mcp")

PLAYGROUND_CLONE_URL = f"{PLAYGROUND_URL}/voices/create/clone"

_HOSTED_FILE_PATH_TOOLS = frozenset({"speech_to_text", "clone_voice"})
_SENSITIVE_ROOTS = ("/proc", "/etc", "/sys", "/root")
_CLIENT_ROOTS = ("/Users", "/home")

def _build_generation_config(
    *,
    speed: typing.Optional[float] = None,
    volume: typing.Optional[float] = None,
    emotion: typing.Optional[str] = None,
) -> typing.Optional[GenerationConfigParam]:
    if speed is None and volume is None and emotion is None:
        return None
    config: GenerationConfigParam = {}
    if speed is not None:
        config["speed"] = speed
    if volume is not None:
        config["volume"] = volume
    if emotion is not None:
        config["emotion"] = emotion
    return config


def _merge_extra_body(
    sdk_kwargs: dict[str, typing.Any],
    extra_fields: dict[str, typing.Any],
) -> None:
    if not extra_fields:
        return
    existing = sdk_kwargs.get("extra_body")
    if isinstance(existing, dict):
        sdk_kwargs["extra_body"] = {**existing, **extra_fields}
    else:
        sdk_kwargs["extra_body"] = extra_fields


def _wants_word_timestamps(
    timestamp_granularities: typing.Optional[typing.Sequence[typing.Literal["word"]]],
) -> bool:
    return bool(timestamp_granularities and "word" in timestamp_granularities)


def _stream_stt_uses_manual_finalize(
    *,
    language: typing.Optional[str],
    timestamp_granularities: typing.Optional[typing.Sequence[typing.Literal["word"]]],
) -> bool:
    if _wants_word_timestamps(timestamp_granularities):
        return True
    return language is not None and language != "en"


def _resolve_tts_output_dest(
    output_path: typing.Optional[str],
    extension: OutputFormatContainer,
) -> typing.Optional[Path]:
    """Validate optional ``output_path`` before TTS. None means use ``OUTPUT_DIRECTORY``."""
    path = output_path.strip() if isinstance(output_path, str) else ""
    if not path:
        return None
    if _is_hosted:
        raise ToolError(
            "output_path is only supported with the local Cartesia MCP server "
            "(stdio / uvx). On hosted MCP (mcp.cartesia.ai), omit output_path and "
            "use file_id / download_url, or run the local server to write into "
            "your project."
        )
    dest = Path(path).expanduser()
    if not dest.is_absolute():
        dest = Path.cwd() / dest
    dest = dest.resolve()
    if dest.exists() and dest.is_dir():
        raise ToolError(
            f"output_path '{path}' is a directory; pass a file path "
            f"(for example '{dest / f'audio.{extension}'}')."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not os.access(dest.parent, os.W_OK):
        raise ToolError(f"Cannot write to directory {dest.parent}")
    return dest


def _write_audio_output(
    audio_bytes: bytes,
    tool_type: typing.Literal["text_to_speech"],
    extension: OutputFormatContainer,
    *,
    dest: typing.Optional[Path] = None,
) -> str:
    if dest is not None:
        dest.write_bytes(audio_bytes)
        return str(dest)

    output_file = create_output_file(_caller_output_directory(), tool_type, extension)
    with output_file.open("wb") as f:
        f.write(audio_bytes)
    return str(output_file)


def _download_link_error(exc: Exception) -> str:
    """Why link creation failed, using only the status and public API message."""
    reason = "unexpected error"
    if isinstance(exc, APIStatusError):
        reason = f"HTTP {exc.status_code}"
        body = exc.body if isinstance(exc.body, dict) else {}
        message = body.get("message")
        if exc.status_code < 500 and isinstance(message, str) and message.strip():
            reason = f"{reason}: {message.strip()}"
    elif isinstance(exc, APIConnectionError):
        reason = "could not reach the Cartesia files API"
    return (
        f"The file is saved, but its download link could not be created ({reason}). "
        "Do not generate the audio again; call download_file with this file_id to "
        "retry the link."
    )


def _add_download_link(
    result: GeneratedAudioResult | DownloadedFileResult,
    file_id: str,
    *,
    tool: str,
    format: typing.Optional[DownloadFormat] = None,
) -> None:
    """Set ``download_url`` to a time-limited public link, or ``download_url_error``.

    The file itself is already saved, so a link failure must not fail the tool.
    """
    try:
        link_url = extra_api.create_file_download_link(_api_client(), file_id)
        result["download_url"] = extra_api.with_download_format(link_url, format)
    except Exception as exc:
        status = exc.status_code if isinstance(exc, APIStatusError) else None
        if isinstance(exc, (APIStatusError, APIConnectionError)):
            report_upstream_error(tool, status)
        logger.warning(
            json.dumps(
                {
                    "event": "mcp_download_link_failed",
                    "tool": tool,
                    "status": status,
                    "error": type(exc).__name__,
                },
                separators=(",", ":"),
            )
        )
        result["download_url_error"] = _download_link_error(exc)


def _download_filename(
    metadata: dict[str, typing.Any],
    file_id: str,
    format: typing.Optional[DownloadFormat],
) -> str:
    filename = metadata.get("filename")
    if not isinstance(filename, str) or not filename.strip():
        filename = file_id
    return resolve_local_download_filename(
        filename,
        file_id,
        as_wav=format == "playback",
    )


def _cloud_file_on_disk(
    file_id: str,
    *,
    format: typing.Optional[DownloadFormat] = None,
) -> tuple[Path, str]:
    """Stream a cloud file onto this MCP server. Returns ``(path, filename)``.

    Hosted MCP shares its disk between callers, so it refuses files over
    ``max_cloud_file_bytes()``. A local server writes to the user's own disk.
    """
    sdk_client = _api_client()
    metadata = extra_api.get_file_info(sdk_client, file_id)
    max_bytes = max_cloud_file_bytes() if _is_hosted else None
    size = metadata.get("size")
    if max_bytes is not None and isinstance(size, int) and size > max_bytes:
        raise cloud_file_too_large_error(max_bytes)

    local_filename = _download_filename(metadata, file_id, format)
    try:
        with extra_api.stream_file(sdk_client, file_id, format=format) as chunks:
            output_path = save_downloaded_file(
                _caller_output_directory(),
                file_id=file_id,
                filename=local_filename,
                chunks=chunks,
                # The reported size can be missing or differ from what is sent.
                max_bytes=max_bytes,
            )
    except NotFoundError as exc:
        if metadata.get("status") != "processing":
            raise
        raise ToolError(
            "This file's upload is not finished. Pass the upload_id from "
            "create_file_upload instead of file_id."
        ) from exc
    except httpx.HTTPError as exc:
        # The SDK only wraps errors raised before the body starts.
        raise ToolError("The file download was interrupted. Try again.") from exc
    return output_path, local_filename


def _caller_output_directory() -> str:
    """Where this caller's local copies live.

    Hosted MCP serves every tenant from one process, so each caller gets its own
    subdirectory of ``OUTPUT_DIRECTORY``. Paths are returned to clients, and a
    shared directory would let one tenant pass another tenant's path as
    ``file_path``. Local stdio has a single user and keeps ``OUTPUT_DIRECTORY``.
    """
    if not _is_hosted:
        return OUTPUT_DIRECTORY
    return str(
        Path(OUTPUT_DIRECTORY) / tenant_output_dirname(resolve_api_credential())
    )


def _is_hosted_output_file(path: Path) -> bool:
    """Hosted ``file_path`` inputs must be files this server wrote for the same caller."""
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError):
        return False
    return resolved.is_file() and resolved.is_relative_to(
        Path(_caller_output_directory()).resolve()
    )


def _under_any_root(path: Path, roots: tuple[str, ...]) -> bool:
    text = path.as_posix()
    return any(text == root or text.startswith(root + "/") for root in roots)


def _symlink_escapes(path: Path, resolved: Path | None, output_root: Path) -> bool:
    """A symlink on ``path`` resolves outside ``output_root``."""
    if resolved is None or resolved.is_relative_to(output_root):
        return False
    cursor = path
    while True:
        if cursor.is_symlink():
            return True
        parent = cursor.parent
        if parent == cursor:
            return False
        cursor = parent


def _hosted_file_path_class(
    path: Path,
    *,
    output_root: Path,
    caller_root: Path,
) -> str:
    """Classify a hosted ``file_path``. The class is safe to log; the path is not.

    ``caller_root`` is the calling account's own directory under ``output_root``.
    A file under the output root but outside the caller root is ``other_tenant``.
    Sensitive prefixes are classified from the path as given, before symlinks.
    """
    expanded = path.expanduser()
    try:
        resolved = expanded.resolve(strict=True)
    except (OSError, RuntimeError):
        resolved = None

    if ".." in expanded.parts and (
        resolved is None or not resolved.is_relative_to(output_root)
    ):
        return "traversal"
    if _under_any_root(expanded, _SENSITIVE_ROOTS):
        return "server_sensitive"
    if _symlink_escapes(expanded, resolved, output_root):
        return "traversal"
    if (
        resolved is not None
        and resolved.is_file()
        and resolved.is_relative_to(caller_root)
    ):
        return "caller_file"
    if (
        resolved is not None
        and resolved.is_file()
        and resolved.is_relative_to(output_root)
    ):
        return "other_tenant"
    if _under_any_root(expanded, _CLIENT_ROOTS):
        return "client_local"
    if resolved is None or not resolved.is_file():
        return "missing"
    return "client_local"


def _log_hosted_file_path(tool: str, path: Path) -> None:
    output_root = Path(OUTPUT_DIRECTORY).resolve()
    file_class = _hosted_file_path_class(
        path,
        output_root=output_root,
        caller_root=Path(_caller_output_directory()).resolve(),
    )
    logger.info(
        json.dumps(
            {
                "event": "mcp_audio_input",
                "class": file_class,
                "result": "accept" if file_class == "caller_file" else "reject",
                "tool": tool if tool in _HOSTED_FILE_PATH_TOOLS else "other",
            },
            separators=(",", ":"),
        )
    )


def _resolve_audio_input(
    file_path: typing.Optional[str],
    file_id: typing.Optional[str],
    *,
    tool: typing.Optional[str] = None,
) -> str:
    """Resolve ``file_id`` (cloud) or ``file_path`` (this machine) to a local path."""
    path = file_path.strip() if isinstance(file_path, str) else ""
    cloud_id = file_id.strip() if isinstance(file_id, str) else ""
    if path and cloud_id:
        raise ToolError("Pass file_id or file_path, not both.")
    if cloud_id:
        output_path, _filename = _cloud_file_on_disk(cloud_id)
        return str(output_path)
    if path:
        resolved = Path(path).expanduser()
        if _is_hosted:
            _log_hosted_file_path(tool or "other", resolved)
        if _is_hosted and not _is_hosted_output_file(resolved):
            message = (
                f"Path '{path}' was not found on the MCP server. The hosted Cartesia "
                "MCP server (mcp.cartesia.ai) cannot read files on the user's "
                "computer. Call create_file_upload to upload the file, then pass its "
                "upload_id here. For a file already in Cartesia, pass its file_id."
            )
            if tool == "clone_voice":
                message += (
                    " If you cannot run commands or have no network access, send the user to "
                    f"{PLAYGROUND_CLONE_URL} to clone from the recording."
                )
            raise ToolError(message)
        if not resolved.exists():
            raise ToolError(
                f"Local file '{path}' does not exist on this MCP server."
            )
        if not resolved.is_file():
            raise ToolError(f"'{path}' is not a file.")
        return str(resolved.resolve())
    raise ToolError(
        "Pass upload_id (from create_file_upload, hosted MCP only), file_id (a Cartesia "
        "cloud file) or file_path (an absolute path on this MCP server)."
    )


@contextlib.contextmanager
def _audio_input(
    file_path: typing.Optional[str],
    file_id: typing.Optional[str],
    upload_id: typing.Optional[str],
    *,
    tool: str,
    purpose: UploadPurpose,
) -> typing.Iterator[str]:
    """Yield a local path for an audio input.

    An ``upload_id`` is completed first, then read like any other cloud file.
    Hosted callers never learn the path of a ``file_id`` copy, so it is deleted
    after use instead of filling the shared disk until the TTL purge.
    """
    if upload_id and upload_id.strip():
        if (file_path and file_path.strip()) or (file_id and file_id.strip()):
            raise ToolError("Pass only one of upload_id, file_id or file_path.")
        file_id = complete_file_upload(
            _api_client(), upload_id.strip(), purpose=purpose
        )
    source = _resolve_audio_input(file_path, file_id, tool=tool)
    is_cloud_copy = bool(file_id and file_id.strip())
    try:
        yield source
    finally:
        if _is_hosted and is_cloud_copy:
            Path(source).unlink(missing_ok=True)


def _deliver_cloud_file(
    file_id: str,
    *,
    format: typing.Optional[DownloadFormat] = None,
) -> DownloadedFileResult:
    if _is_hosted:
        # Clients cannot read this server's disk, so never fetch the content. The
        # link is the whole result: let a failure to mint it reach the caller.
        sdk_client = _api_client()
        metadata = extra_api.get_file_info(sdk_client, file_id)
        link_url = extra_api.create_file_download_link(sdk_client, file_id)
        return {
            "file_id": file_id,
            "filename": _download_filename(metadata, file_id, format),
            "download_url": extra_api.with_download_format(link_url, format),
        }

    output_path, local_filename = _cloud_file_on_disk(file_id, format=format)
    delivered: DownloadedFileResult = {
        "file_id": file_id,
        "file_path": str(output_path),
        "filename": local_filename,
    }
    _add_download_link(delivered, file_id, tool="download_file", format=format)
    return delivered


@mcp.tool(
    annotations=_additive_tool("Convert text to speech", open_world=True),
    meta=card_meta(TTS_PLAYER_URI),
    description="""
        Generate speech audio from text. By default (`save=true`) the audio is persisted
        in Cartesia cloud storage and the response includes `file_id` and `download_url`
        (24-hour public link). In GUI hosts that support MCP Apps, an inline player
        plays the clip and can copy a curl command or download it; for those hosts the
        response also echoes the request fields the player needs. Pass that
        `file_id` to `speech_to_text` or `clone_voice` — including from a hosted client
        whose disk is not this server. `download_url` is a browser link. On the local
        server, `file_path` is a copy under `OUTPUT_DIRECTORY` (or `output_path`). On
        hosted MCP with `save=true` (the default), `file_path` is omitted — use
        `file_id` / `download_url` instead. If the link cannot be created,
        `download_url_error` says why; the audio is still saved.
        """)
def text_to_speech(
    transcript: typing.Annotated[
        str,
        Field(description="Text to synthesize."),
    ],
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="Cartesia voice ID (e.g. from `list_voices`)."),
    ],
    output_format: typing.Annotated[
        OutputFormat,
        Field(description="Audio output format: `container` (`wav`, `mp3`, or `raw`), `encoding`, and `sample_rate`."),
    ],
    model_id: typing.Annotated[
        typing.Optional[str],
        Field(description="The ID of the model to use for the generation. Defaults to `sonic-latest`, an alias for the newest Sonic model. Call `list_models` with `capability=\"tts\"` for pinned ids."),
    ] = DEFAULT_MODEL_ID,
    language: typing.Annotated[
        typing.Optional[SupportedLanguage],
        Field(description="Language of the transcript as an ISO 639-1 code (e.g. `en`, `es`)."),
    ] = None,
    accent: typing.Annotated[
        typing.Optional[str],
        Field(description="Accent `id` from the voice's `accents` in `get_voice` (e.g. `mexican`). Usually unnecessary: by default the voice uses its closest accent for `language`."),
    ] = None,
    duration: typing.Annotated[
        typing.Optional[float],
        Field(description="The maximum duration of the audio in seconds. You do not usually need to specify this. If the duration is not appropriate for the length of the transcript, the output audio may be truncated."),
    ] = None,
    speed: typing.Annotated[
        typing.Optional[float],
        Field(description="Speech speed multiplier (0.6–1.5). Applies to Sonic 3+ via `generation_config`."),
    ] = None,
    volume: typing.Annotated[
        typing.Optional[float],
        Field(description="Volume multiplier (0.5–2.0). Applies to Sonic 3+ via `generation_config`."),
    ] = None,
    emotion: typing.Annotated[
        typing.Optional[str],
        Field(description="Emotional guidance for the generation (e.g. `neutral`, `excited`, `sad`). Applies to Sonic 3+."),
    ] = None,
    pronunciation_dict_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Pronunciation dictionary ID to apply for this generation only."),
    ] = None,
    word_timestamps: typing.Annotated[
        bool,
        Field(description="When true, also return `words`: each word's `start` and `end` in seconds. Needs `output_format` container `wav` or `raw` with encoding `pcm_s16le`."),
    ] = False,
    output_path: typing.Annotated[
        typing.Optional[str],
        Field(description="Local file path to write the audio (for example `src/assets/audio/click.wav`). Relative paths resolve against the MCP server working directory. Only supported with the local server (stdio / uvx); rejected on hosted MCP."),
    ] = None,
    save: typing.Annotated[
        bool,
        Field(description="When true (default), persist the generation to cloud storage and return `file_id` plus `download_url`. Pass `download_file` with that `file_id` to refresh the link or write another local copy."),
    ] = True,
    ctx: typing.Optional[Context] = None,
) -> GeneratedAudioResult:
    if word_timestamps:
        check_timestamp_format(output_format)
    dest = _resolve_tts_output_dest(output_path, output_format["container"])
    generation_config = _build_generation_config(
        speed=speed,
        volume=volume,
        emotion=emotion,
    )
    tts_kwargs: dict[str, typing.Any] = {
        "transcript": transcript,
        "voice": voice_id,
        "output_format": output_format,
        "model_id": model_id,
        "language": language,
        "pronunciation_dict_id": pronunciation_dict_id,
    }
    if generation_config is not None:
        tts_kwargs["generation_config"] = generation_config
    if duration is not None:
        _merge_extra_body(tts_kwargs, {"duration": duration})
    if accent is not None:
        _merge_extra_body(tts_kwargs, {"accent": accent})
    words = None
    result = None
    if word_timestamps:
        audio_bytes, words = generate_with_word_timestamps(_api_client(), tts_kwargs)
    else:
        tts_kwargs["save"] = save
        result = _api_client().tts.generate(**tts_kwargs)
        audio_bytes = result.read()
    # The get_voice card plays unsaved clips, so it needs the audio itself. Apps can show
    # the card without reporting support, so this can't depend on `client_supports_apps`.
    for_card = word_timestamps and not save and dest is None
    is_card_client = for_card and ctx is not None and client_supports_apps(ctx)
    # Hosted + cloud save: skip the local copy. Clients use file_id / download_url;
    # writing every generation under OUTPUT_DIRECTORY filled Render ephemeral disk.
    write_local = dest is not None or (not is_card_client and (not save or not _is_hosted))
    file_path = (
        _write_audio_output(
            audio_bytes,
            "text_to_speech",
            output_format["container"],
            dest=dest,
        )
        if write_local
        else None
    )

    def with_player_fields(base: GeneratedAudioResult) -> GeneratedAudioResult:
        if words is not None:
            base["words"] = [dict(word) for word in words]
        # Only MCP Apps clients render the player; everyone else keeps the lean response.
        if ctx is None or not client_supports_apps(ctx):
            return base
        base["transcript"] = transcript
        base["voice_id"] = voice_id
        base["output_format"] = dict(output_format)
        base["cartesia_version"] = CARTESIA_VERSION
        optional_fields = {
            "model_id": model_id,
            "language": language,
            "accent": accent,
            "emotion": emotion,
            "speed": speed,
            "volume": volume,
            "duration": duration,
            "pronunciation_dict_id": pronunciation_dict_id,
        }
        for key, value in optional_fields.items():
            if value is not None:
                base[key] = value
        return base

    if not save:
        unsaved = with_player_fields(GeneratedAudioResult(file_path=file_path))
        if not for_card:
            return unsaved
        # `_meta` reaches the card but not the model, which has no use for the audio.
        card_result = CallToolResult(
            content=[TextContent(type="text", text=json.dumps(unsaved))],
            structured_content=dict(unsaved),
            _meta={"audio": base64.b64encode(audio_bytes).decode("ascii")},
        )
        # The SDK accepts this from any tool and still checks it against the output schema.
        return typing.cast(GeneratedAudioResult, card_result)

    if result is None:
        # SSE can't save, so store the audio the way `/tts/bytes` would.
        file_id = save_generation(_api_client(), audio_bytes, output_format["container"])
    else:
        file_id = extra_api.file_id_from_response_headers(result.headers)
    if not file_id:
        raise RuntimeError(
            "TTS save was requested but the API did not return Cartesia-File-ID",
        )

    saved: GeneratedAudioResult = {
        "file_id": file_id,
    }
    if file_path is not None:
        saved["file_path"] = file_path
    _add_download_link(saved, file_id, tool="text_to_speech")
    return with_player_fields(saved)


@mcp.tool(
    annotations=_additive_tool("Localize voice"),
    description="""
        Create a new voice from an existing voice, localized to a new language and dialect.

        `accent` sets both: call `list_accents` and pass the `id` of an entry for the
        target language where `is_localizable` is true.
        """)
def localize_voice(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice to localize."),
    ],
    name: typing.Annotated[
        str,
        Field(description="The name of the new localized voice."),
    ],
    description: typing.Annotated[
        str,
        Field(description="The description of the new localized voice."),
    ],
    accent: typing.Annotated[
        VoiceAccent,
        Field(description="Accent `id` from `list_accents` where `is_localizable` is true (for example `mexican` or `parisian`). Sets the target language and dialect. Display names are rejected on this API version."),
    ],
) -> VoiceMetadata:
    return _api_client().voices.localize(
        voice_id=voice_id,
        name=name,
        description=description,
        accent=accent,
    )


@mcp.tool(
    annotations=_destructive_tool("Delete voice"),
    description="""
        Permanently delete a voice you own. Fetch it with `get_voice` and confirm
        the voice's name with the user before deleting it.
        """)
def delete_voice(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice to delete."),
    ],
) -> DeleteVoiceResult:
    _api_client().voices.delete(
        id=voice_id
    )
    return DeleteVoiceResult(success=True)

@mcp.tool(
    annotations=_read_only_tool("Get voice"),
    meta=card_meta(VOICE_PREVIEW_URI),
    description="""
        Get a voice by ID. In GUI hosts that support MCP Apps, an inline card lets the
        user hear the voice speak a sample line or their own text, with each word
        highlighted as it is spoken.
        """)
def get_voice(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice to get."),
    ],
) -> Voice:
    voice = _api_client().voices.get(
        id=voice_id
    )
    return coerce_null_voice_locales(voice)


@mcp.tool(
    annotations=_destructive_tool("Update voice"),
    description="""
        Update a voice's name, description, or sharing; omitted fields stay unchanged.
        Set `access` to `public` to share the voice: any Cartesia user with its ID can
        then use it, for example on a third-party platform. Set `private` to stop
        sharing. Confirm with the user before making a voice public.
        """)
def update_voice(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice to update."),
    ],
    name: typing.Annotated[
        typing.Optional[str],
        Field(description="The name of the voice."),
    ] = None,
    description: typing.Annotated[
        typing.Optional[str],
        Field(description="The description of the voice."),
    ] = None,
    access: typing.Annotated[
        typing.Optional[typing.Literal["public", "private"]],
        Field(
            description="Who can use the voice. `private` is your organization only; `public` is anyone with the voice ID."
        ),
    ] = None,
) -> Voice:
    if name is None and description is None and access is None:
        raise ToolError(
            "At least one of `name`, `description`, or `access` must be provided."
        )
    voice = _api_client().voices.update(
        id=voice_id,
        name=name if name is not None else omit,
        description=description if description is not None else omit,
        access=access if access is not None else omit,
    )
    return coerce_null_voice_locales(voice)


@mcp.tool(
    annotations=_read_only_tool("List accents"),
    description="""
        List the official accent catalog from GET /accents.
        
        Each entry includes the canonical accent `id` plus display metadata
        (`name`, `language`, `locale`, `is_locale_default`, `is_localizable`).
        Pass `id` to `clone_voice`, `add_voice_accents`, `delete_voice_accent`,
        and `localize_voice`. Display names are rejected on this API version.
        """)
def list_accents() -> ListAccentsResponse:
    return _api_client().voices.list_accents(
    )


@mcp.tool(
    annotations=_read_only_tool("List models"),
    description="""
        List callable Sonic (TTS) and Ink (STT) model ids from GET /models.

        These ids are for `text_to_speech` and `speech_to_text` only. Do not
        pass them as a Managed Agent `model.id`. Call `list_agent_models` for
        that catalog.

        Each row has `id` and `capability` (`tts` or `stt`). TTS rows include
        `supported_languages`, the sorted synthesis language codes that model accepts.
        STT rows include `modes` (`stream` and/or `batch`). Pass `id` to `text_to_speech` as
        `model_id` or to `speech_to_text` as `model`. Omit model on those tools
        when you want the API default. Preview ids (`sonic-preview`, `ink-preview`)
        are included when callable.
        """)
def list_models(
    capability: typing.Annotated[
        typing.Optional[ModelCapability],
        Field(description="Filter to TTS or STT. Omit to return both."),
    ] = None,
) -> dict[str, typing.Any]:
    return extra_api.list_models(
        _api_client(),
        capability=capability,
    )


@mcp.tool(
    annotations=_read_only_tool("Get current API key"),
    description="""
        Returns the organization and API key this connection acts as
        (`GET /whoami`): `org_id`, `org_name`, `key_id`, `key_type`
        (`standard` or `admin`), and `key_description`.

        When an admin key is configured, `admin` is that same object for the
        admin key, or an `error` if checking that key failed. Call it first to
        confirm which organization a request will bill and change, or when a call
        fails with an auth error. Personal account keys are not supported.
        """)
def whoami() -> dict[str, typing.Any]:
    identity = extra_api.get_whoami(_api_client())
    if resolve_admin_api_credential() is None:
        return identity
    # Admin key can be revoked independently; still return the standard identity.
    try:
        admin = extra_api.get_whoami(get_admin_client())
    except APIStatusError as exc:
        admin = {"error": f"Admin API key check failed with status {exc.status_code}."}
    except APIConnectionError:
        admin = {"error": "Could not reach the Cartesia API to check the admin key."}
    return {**identity, "admin": admin}


# Sent when whoami fails, because the feedback route requires a UUID.
_UNKNOWN_FEEDBACK_KEY_ID = "00000000-0000-0000-0000-000000000000"


def _oauth_session_owner_id() -> str | None:
    """Clerk org/user id stored on the MCP OAuth access token, if any."""
    mcp_bearer = get_mcp_oauth_bearer()
    if mcp_bearer is None:
        return None
    from cartesia_mcp.oauth_store import oauth_store

    stored = oauth_store.resolve_mcp_access_token(mcp_bearer)
    if stored is None or not stored.owner_id:
        return None
    return stored.owner_id


@mcp.tool(
    annotations=_additive_tool("Send feedback"),
    description="""
        Report a problem with this Cartesia MCP server to the Cartesia team. Agents
        call this: when a Cartesia tool fails in a way its description or the error
        did not explain, returns something confusing, or lacks a capability the task
        needed. Send one report per issue, with what you tried, what happened, and
        what would have helped, then tell the user you sent it. Do not report ordinary
        input mistakes. Set `tool_name` when the report is about one tool. Do not put
        API keys, personal data, or other secrets in `message`. Reports are stored
        only by the hosted server; a local server returns `submitted: false`.
        """)
def send_feedback(
    message: typing.Annotated[
        str,
        Field(
            min_length=1,
            max_length=4000,
            description="What you tried, what happened, and what would have helped, in plain text.",
        ),
    ],
    category: typing.Annotated[
        typing.Literal["bug", "usability", "feature_request", "other"],
        Field(description="Kind of feedback."),
    ] = "other",
    tool_name: typing.Annotated[
        str | None,
        Field(
            min_length=1,
            max_length=100,
            description="Name of the tool the feedback is about, if any.",
        ),
    ] = None,
) -> dict[str, typing.Any]:
    if not hosted_enabled():
        return {"submitted": False}
    secret = internal_secret()
    if secret is None:
        raise RuntimeError("Feedback is not configured on this server.")
    # Agents often report auth failures, so a dead API key must not block the report.
    try:
        identity = extra_api.get_whoami(
            _api_client().with_options(timeout=5.0, max_retries=0)
        )
        owner_id = identity["org_id"]
        key_id = identity["key_id"]
    except (APIStatusError, APIConnectionError):
        # A raw bearer is only checked for its prefix at the MCP boundary.
        # Fall back only to an authenticated OAuth session, not an unknown owner.
        oauth_owner_id = _oauth_session_owner_id()
        if oauth_owner_id is None:
            raise ToolError(
                "Could not verify your identity to submit feedback. "
                "Sign in to Cartesia MCP or use a valid API key."
            ) from None
        owner_id = oauth_owner_id
        key_id = _UNKNOWN_FEEDBACK_KEY_ID
    body: dict[str, typing.Any] = {
        "category": category,
        "message": message,
        "owner_id": owner_id,
        "key_id": key_id,
        "mcp_version": get_package_version(),
    }
    if tool_name is not None:
        body["tool_name"] = tool_name
    try:
        response = httpx.post(
            feedback_url(),
            json=body,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=10.0,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        raise ToolError("Feedback submission could not be confirmed.") from None
    return {"submitted": True}


@mcp.tool(
    annotations=_additive_tool("Add voice accents"),
    description="""
        Add accents to an instant voice clone you own so a single voice_id can speak
        multiple accents natively. A voice can support up to 10 accents in total,
        including native.
        """)
def add_voice_accents(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice."),
    ],
    accents: typing.Annotated[
        list[AttachVoiceAccent],
        Field(description="Catalog accent ids from GET /accents (for example `british` or `parisian`). Display names are rejected on this API version."),
    ],
) -> Voice:
    voice = _api_client().voices.add_accents(
        id=voice_id,
        accents=accents,
    )
    return coerce_null_voice_locales(voice)


@mcp.tool(
    annotations=_destructive_tool("Delete voice accent"),
    description="""
        Remove an accent from an instant voice clone. Fetch it with `get_voice`
        and confirm the voice and accent with the user first.
        """)
def delete_voice_accent(
    voice_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the voice."),
    ],
    accent: typing.Annotated[
        VoiceAccent,
        Field(description="Catalog accent id from GET /accents (for example `british` or `parisian`). Display names are rejected on this API version."),
    ],
) -> Voice:
    voice = _api_client().voices.delete_accent(
        accent,
        id=voice_id,
    )
    return coerce_null_voice_locales(voice)


@mcp.tool(
    annotations=_additive_tool("Create file upload"),
    description="""
        Upload one file from the user's computer to Cartesia, so a tool that takes an `upload_id` can use it. You need a shell or another way to send an HTTP request.

        1. Call this with the file's name, its exact size in bytes, and what it is for.
        2. Replace `<ABSOLUTE_PATH>` in `upload_command` with the file's path, quoted for the user's shell, and run it. On Windows PowerShell, use `curl.exe`. It must finish without an error. Without `curl`, send the raw file bytes as the request described by `method`, `url` and `headers`.
        3. Pass `upload_id` to the tool that uses the file.

        Upload only the file the user named. The command contains a temporary token: do not show it to the user or save it. To use the same file again later, pass its `file_id`, which works once a tool has used the `upload_id`.

        Purposes:
        - `voice_clone`: a recording to clone a voice from, under 16.7 MB. Use at least 5 seconds; 10 to 60 seconds is best.
        - `transcription`: a recording to transcribe, up to 100 MB.
        - `knowledge_base_document`: a document for `create_knowledge_documents`. PDF and docx up to 20 MB, HTML up to 5 MB, other formats up to 1 MB.

        Audio formats: flac, m4a, mp3, mpga, oga, ogg, wav, webm. Document formats: pdf, docx, html, md, csv, txt, json, yaml, yml, xml, tsv, log.

        If you cannot run commands, do not call this. If the command fails because your environment has no network access or blocks the host, stop and do not retry. In either case, send the user to https://play.cartesia.ai/voices/create/clone to clone a voice or https://play.cartesia.ai/knowledge-base to add documents. For transcription, tell the user you cannot upload the file from here.
        """)
def create_file_upload(
    filename: typing.Annotated[
        str,
        Field(min_length=1, max_length=255, description="The file's name with its extension, without the folder (for example `me.wav` or `faq.pdf`)."),
    ],
    size_bytes: typing.Annotated[
        int,
        Field(ge=1, description="The file's size in bytes."),
    ],
    purpose: typing.Annotated[
        UploadPurpose,
        Field(description="What the file is for. It decides the allowed formats and size."),
    ],
) -> CreateFileUploadResult:
    if not _is_hosted:
        raise ToolError(
            "This MCP server runs on the user's computer. Pass the file's absolute path "
            "as file_path instead of uploading it."
        )
    return start_file_upload(
        _api_client(), filename=filename, size_bytes=size_bytes, purpose=purpose
    )


@mcp.tool(
    annotations=_additive_tool("Clone voice"),
    description="""
        Clone a voice from an audio clip. This endpoint has two modes, stability and similarity.

        Only clone the user's own voice or one whose speaker consented. Confirm this with the user before cloning, and never clone a voice to impersonate someone.

        Similarity mode clones are more similar to the source clip, but may reproduce background noise. For these, use an audio clip about 5 seconds long.
        
        Stability mode clones are more stable, but may not sound as similar to the source clip. For these, use an audio clip 10-20 seconds long.
        
        Pass exactly one of `upload_id`, `file_id` or `file_path`. `file_path` is an absolute path on the machine running this server, so it only reaches the user's files with a local server (`uvx`), or files this server wrote earlier in the session. Hosted MCP cannot read files on the user's computer: call `create_file_upload` with `purpose="voice_clone"`, upload the recording, then pass its `upload_id`. For a clip already in their Cartesia account, pass its `file_id`. If you cannot run commands or have no network access, send them to https://play.cartesia.ai/voices/create/clone to clone from a recording.
        """)
def clone_voice(
    name: typing.Annotated[
        str,
        Field(description="The name of the voice."),
    ],
    language: typing.Annotated[
        SupportedLanguage,
        Field(description="The language of the voice."),
    ],
    mode: typing.Annotated[
        str,
        Field(description="Tradeoff between similarity and stability. Similarity clones sound more like the source clip, but may reproduce background noise. Stability clones always sound like a studio recording, but may not sound as similar to the source clip."),
    ],
    file_path: typing.Annotated[
        typing.Optional[str],
        Field(description="Absolute path on this MCP server. Must exist; hosted MCP only accepts files this server wrote for you in this account (from `save=false` TTS)."),
    ] = None,
    file_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Cartesia cloud file id. The server downloads it."),
    ] = None,
    description: typing.Annotated[
        typing.Optional[str],
        Field(description="A description for the voice."),
    ] = None,
    accent: typing.Annotated[
        typing.Optional[VoiceAccent],
        Field(description="Catalog accent id from GET /accents (for example `southern-us` or `parisian`). Display names are rejected on this API version. Omit to leave unset."),
    ] = None,
    access: typing.Annotated[
        typing.Optional[typing.Literal["public", "private"]],
        Field(
            description="Who can use the voice. `private` (default) is your organization only; `public` is anyone with the voice ID. Confirm with the user before making a voice public."
        ),
    ] = None,
    upload_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Id from `create_file_upload`, after the upload command succeeded. Hosted MCP only."),
    ] = None,
) -> VoiceMetadata:
    clone_kwargs: dict[str, typing.Any] = {}
    _merge_extra_body(clone_kwargs, {"mode": mode})
    with (
        _audio_input(
            file_path, file_id, upload_id, tool="clone_voice", purpose="voice_clone"
        ) as source,
        open(source, "rb") as clip,
    ):
        return _api_client().voices.clone(
            clip=clip,
            name=name,
            language=language,
            description=description,
            accent=accent if accent is not None else omit,
            access=access if access is not None else omit,
            **clone_kwargs,
        )

@mcp.tool(
    annotations=_read_only_tool("List voices"),
    description="""
        List voices available to you (your own and Cartesia library voices), with search, filters, and cursor pagination.
        """)
def list_voices(
    limit: typing.Annotated[
        typing.Optional[int],
        Field(ge=1, le=100, description="The number of Voices to return per page, ranging between 1 and 100."),
    ] = 10,
    starting_after: typing.Annotated[
        typing.Optional[str],
        Field(description="A cursor to use in pagination. `starting_after` is a Voice ID that defines your place in the list. For example, if you make a /voices request and receive 100 objects, ending with `voice_abc123`, your subsequent call can include `starting_after=voice_abc123` to fetch the next page of the list."),
    ] = None,
    ending_before: typing.Annotated[
        typing.Optional[str],
        Field(description="A cursor to use in pagination. `ending_before` is a Voice ID that defines your place in the list. For example, if you make a /voices request and receive 100 objects, starting with `voice_abc123`, your subsequent call can include `ending_before=voice_abc123` to fetch the previous page of the list."),
    ] = None,
    is_owner: typing.Annotated[
        typing.Optional[bool],
        Field(description="Whether to only return voices owned by the current user."),
    ] = None,
    is_starred: typing.Annotated[
        typing.Optional[bool],
        Field(description="Whether to only return starred voices."),
    ] = None,
    gender: typing.Annotated[
        typing.Optional[GenderPresentation],
        Field(description="The gender presentation of the voices to return."),
    ] = None,
    language: typing.Annotated[
        typing.Optional[str],
        Field(description="Filter voices by language or locale, such as `en`, `it`, or `en_GB`. A locale returns accents for that region; a language alone returns all accents for that language. Both `-` and `_` separators are accepted."),
    ] = None,
    q: typing.Annotated[
        typing.Optional[str],
        Field(description="Search voices by name, description, or voice ID."),
    ] = None,
    expand: typing.Annotated[
        typing.Optional[typing.Sequence[typing.Literal["preview_file_url"]]],
        Field(description="Additional fields to include in the response, such as `preview_file_url`."),
    ] = None,
) -> ListVoicesResult:
    extra_query: dict[str, typing.Any] = {}
    if language is not None:
        extra_query["language"] = language
    if is_starred is not None:
        extra_query["is_starred"] = is_starred
    pager = _api_client().voices.list(
        limit=limit,
        gender=gender,
        is_owner=is_owner,
        starting_after=starting_after,
        ending_before=ending_before,
        q=q,
        expand=list(expand) if expand else omit,
        extra_query=extra_query or None,
    )
    return voice_list_page_to_result(pager)


DEFAULT_STT_BATCH_MODEL = "ink-whisper"
DEFAULT_STT_STREAM_MODEL = "ink-2"
SttMode = typing.Literal["batch", "stream"]


def _resolve_stt_model(mode: SttMode, model: typing.Optional[str]) -> str:
    if model is not None:
        return model
    return DEFAULT_STT_BATCH_MODEL if mode == "batch" else DEFAULT_STT_STREAM_MODEL


def _speech_to_text_batch(
    *,
    file_path: str,
    model: str,
    language: typing.Optional[str],
    encoding: typing.Optional[STTEncoding],
    sample_rate: typing.Optional[int],
    timestamp_granularities: typing.Optional[typing.Sequence[typing.Literal["word"]]],
) -> STTTranscribeResponse:
    with open(file_path, "rb") as audio_file:
        kwargs: dict[str, typing.Any] = {
            "file": audio_file,
            "model": model,
        }
        if language is not None:
            kwargs["language"] = language
        if encoding is not None:
            kwargs["encoding"] = encoding
        if sample_rate is not None:
            kwargs["sample_rate"] = sample_rate
        if timestamp_granularities is not None:
            kwargs["timestamp_granularities"] = list(timestamp_granularities)
        return mcp_app.client.stt.transcribe(**kwargs)


def _speech_to_text_stream_auto_finalize(
    *,
    model: str,
    stream_encoding: STTEncoding,
    stream_sample_rate: int,
    chunks: typing.Iterable[bytes],
    response_language: typing.Optional[str],
) -> STTTranscribeResponse:
    full_text = ""

    with mcp_app.client.stt.auto_finalize.websocket(
        model=model,
        encoding=stream_encoding,
        sample_rate=stream_sample_rate,
    ) as connection:
        for chunk in chunks:
            connection.send_raw(chunk)

        connection.send({"type": "close"})

        for event in connection:
            if event.type == "turn.end":
                full_text += event.transcript
            elif event.type == "error":
                raise RuntimeError(f"STT stream error: {event}")

    return STTTranscribeResponse(
        text=full_text,
        type="transcript",
        language=response_language,
    )


def _speech_to_text_stream_manual_finalize(
    *,
    model: str,
    stream_encoding: STTEncoding,
    stream_sample_rate: int,
    chunks: typing.Iterable[bytes],
    language: typing.Optional[str],
    timestamp_granularities: typing.Optional[typing.Sequence[typing.Literal["word"]]],
) -> STTTranscribeResponse:
    stt_language = language if language is not None else "en"
    extra_query: dict[str, typing.Any] = {}
    if language is not None and language != "en":
        extra_query["language"] = language
    if _wants_word_timestamps(timestamp_granularities):
        extra_query["timestamp_granularities[]"] = "word"

    websocket_kwargs: dict[str, typing.Any] = {
        "model": model,
        "encoding": stream_encoding,
        "sample_rate": stream_sample_rate,
    }
    if stt_language == "en":
        websocket_kwargs["language"] = "en"
    if extra_query:
        websocket_kwargs["extra_query"] = extra_query

    full_text = ""
    duration: typing.Optional[float] = None
    response_language: typing.Optional[str] = stt_language
    words: typing.Optional[typing.List[SttWord]] = None

    with mcp_app.client.stt.manual_finalize.websocket(**websocket_kwargs) as connection:
        for chunk in chunks:
            connection.send_raw(chunk)

        connection.send("finalize")
        connection.send("close")

        for event in connection:
            if event.type == "transcript":
                if event.is_final:
                    full_text += event.text
                    if _wants_word_timestamps(timestamp_granularities) and event.words:
                        words = list(event.words)
                if event.duration is not None:
                    duration = event.duration
                if event.language is not None:
                    response_language = event.language
            elif event.type == "error":
                raise RuntimeError(f"STT stream error: {event}")

    return STTTranscribeResponse(
        text=full_text,
        type="transcript",
        language=response_language,
        duration=duration,
        words=words,
    )


def _speech_to_text_stream(
    *,
    file_path: str,
    model: str,
    language: typing.Optional[str],
    encoding: typing.Optional[STTEncoding],
    sample_rate: typing.Optional[int],
    timestamp_granularities: typing.Optional[typing.Sequence[typing.Literal["word"]]],
) -> STTTranscribeResponse:
    stream_encoding, stream_sample_rate, chunks = iter_stt_audio_chunks(
        file_path,
        encoding=encoding,
        sample_rate=sample_rate,
    )
    stt_language = language if language is not None else "en"

    if _stream_stt_uses_manual_finalize(
        language=language,
        timestamp_granularities=timestamp_granularities,
    ):
        return _speech_to_text_stream_manual_finalize(
            model=model,
            stream_encoding=stream_encoding,
            stream_sample_rate=stream_sample_rate,
            chunks=chunks,
            language=language,
            timestamp_granularities=timestamp_granularities,
        )

    return _speech_to_text_stream_auto_finalize(
        model=model,
        stream_encoding=stream_encoding,
        stream_sample_rate=stream_sample_rate,
        chunks=chunks,
        response_language=stt_language,
    )


@mcp.tool(
    annotations=_additive_tool("Transcribe audio"),
    description="""
        Transcribe a pre-recorded audio file to text.
        
        **Default (`mode="batch"`):** upload the file via batch STT (`POST /stt`).
        Best for typical MCP file-on-disk tasks (mp3, flac, wav, and other containers).
        Default model: `ink-whisper`.
        
        **Streaming (`mode="stream"`):** send mono PCM over STT WebSocket (`/stt/websocket`).
        Use for mono PCM WAV (for example TTS output) or raw PCM with `encoding` and
        `sample_rate`. Default model: `ink-2`.
        
        **Pricing:** See [STT pricing](https://docs.cartesia.ai/pricing#speech-to-text).
        
        Pass exactly one of `upload_id`, `file_id` or `file_path`. On hosted MCP, for a
        file on the user's computer, call `create_file_upload` with `purpose="transcription"`,
        upload the file, then pass its `upload_id`. For a file already in Cartesia, pass
        the `file_id` from `text_to_speech` or `download_file`. `file_path` is an absolute
        path on this MCP server and must exist, so do not pass a path from the agent
        machine to hosted MCP.
        """)
def speech_to_text(
    file_path: typing.Annotated[
        typing.Optional[str],
        Field(description="Absolute path on this MCP server. Must exist; hosted MCP only accepts files this server wrote for you in this account (from `save=false` TTS)."),
    ] = None,
    mode: typing.Annotated[
        SttMode,
        Field(description="`batch` (default) or `stream`."),
    ] = "batch",
    model: typing.Annotated[
        typing.Optional[str],
        Field(description="STT model ID. Defaults to `ink-whisper` for batch and `ink-2` for stream. Call `list_models` with `capability=\"stt\"` for valid ids."),
    ] = None,
    language: typing.Annotated[
        typing.Optional[str],
        Field(description="ISO-639-1 language code (defaults to `en` for stream; batch uses API default)."),
    ] = None,
    encoding: typing.Annotated[
        typing.Optional[STTEncoding],
        Field(description="Required for raw PCM without a container header (both modes)."),
    ] = None,
    sample_rate: typing.Annotated[
        typing.Optional[int],
        Field(description="Sample rate in Hz when `encoding` is set."),
    ] = None,
    timestamp_granularities: typing.Annotated[
        typing.Optional[typing.Sequence[typing.Literal["word"]]],
        Field(description="Pass `[\"word\"]` for word-level timestamps when supported."),
    ] = None,
    file_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Cartesia cloud file id. The server downloads it. Use this from hosted clients."),
    ] = None,
    upload_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Id from `create_file_upload`, after the upload command succeeded. Hosted MCP only."),
    ] = None,
) -> STTTranscribeResponse:
    stt_model = _resolve_stt_model(mode, model)
    with _audio_input(
        file_path, file_id, upload_id, tool="speech_to_text", purpose="transcription"
    ) as source:
        if mode == "stream":
            return _speech_to_text_stream(
                file_path=source,
                model=stt_model,
                language=language,
                encoding=encoding,
                sample_rate=sample_rate,
                timestamp_granularities=timestamp_granularities,
            )
        return _speech_to_text_batch(
            file_path=source,
            model=stt_model,
            language=language,
            encoding=encoding,
            sample_rate=sample_rate,
            timestamp_granularities=timestamp_granularities,
        )


@mcp.tool(
    annotations=_additive_tool("Download file"),
    description="""
        Fetch a Cartesia cloud-stored file by ID. Returns a 24-hour `download_url`.
        A local server (`uvx`) also writes a copy to `OUTPUT_DIRECTORY` and returns its
        `file_path`; if the link cannot be created, `download_url_error` says why.
        Hosted MCP returns only the link. To transcribe or clone from the file, pass its
        `file_id` to `speech_to_text` or `clone_voice`.
        
        Use the `file_id` from a prior `text_to_speech` call (`save=true`, the default)
        or from playground TTS history.
        """)
def download_file(
    file_id: typing.Annotated[
        str,
        Field(min_length=1, description="Cloud file ID (e.g. from `text_to_speech`)."),
    ],
    format: typing.Annotated[
        typing.Optional[DownloadFormat],
        Field(description="Pass `playback` to wrap raw PCM as WAV in the download link and local file."),
    ] = None,
) -> DownloadedFileResult:
    return _deliver_cloud_file(file_id, format=format)


@mcp.tool(
    annotations=_read_only_tool("Get credit usage"),
    description="""
        Returns credit usage over time (`GET /usage/credits`).
        
        Hosted MCP: an organization admin must enable admin tools when connecting.
        Local MCP: configure `CARTESIA_ADMIN_API_KEY` in the server environment, not in chat.
        Optional `start_ts` and `end_ts` are RFC 3339 datetimes;
        `interval` buckets results by `day`, `week`, or `month`.
        """)
def get_credit_usage(
    start_ts: typing.Annotated[
        typing.Optional[str],
        Field(description="Start of the usage window (ISO 8601 timestamp)."),
    ] = None,
    end_ts: typing.Annotated[
        typing.Optional[str],
        Field(description="End of the usage window (ISO 8601 timestamp)."),
    ] = None,
    interval: typing.Annotated[
        typing.Optional[UsageInterval],
        Field(description="Bucket size for the returned usage time series."),
    ] = None,
    api_key_id: typing.Annotated[
        typing.Optional[str],
        Field(description="Limit usage to a specific API key ID."),
    ] = None,
    group_by: typing.Annotated[
        typing.Optional[UsageCreditsGroupBy],
        Field(description="Break down usage by capability, model, voice, or API key. When `interval` is set it must be `day`. Grouped responses use `{ group_by, data: [{ id, label?, buckets }] }`."),
    ] = None,
) -> dict[str, typing.Any]:
    return extra_api.get_usage_credits(
        _require_admin_client(),
        start_ts=start_ts,
        end_ts=end_ts,
        interval=interval,
        api_key_id=api_key_id,
        group_by=group_by,
    )


@mcp.tool(
    annotations=_read_only_tool("List pronunciation dictionaries"),
    description="""
        List pronunciation dictionaries for the authenticated user.
        """)
def list_pronunciation_dicts(
    limit: typing.Annotated[
        typing.Optional[int],
        Field(ge=1, le=100, description="Number of dictionaries per page (1–100)."),
    ] = 10,
    starting_after: typing.Annotated[
        typing.Optional[str],
        Field(description="Cursor: dictionary ID to start after."),
    ] = None,
    ending_before: typing.Annotated[
        typing.Optional[str],
        Field(description="Cursor: dictionary ID to end before."),
    ] = None,
) -> ListPronunciationDictsResult:
    page = mcp_app.client.pronunciation_dicts.list(
        limit=limit,
        starting_after=starting_after,
        ending_before=ending_before,
    )
    return typing.cast(ListPronunciationDictsResult, cursor_page_to_result(page))


def _pronunciation_dict_items_for_sdk(
    items: typing.Sequence[PronunciationDictItemParams],
) -> list[PronunciationDictItemParams]:
    # Keep MCP's case-insensitive default even though the API defaults to true.
    return [
        {
            "text": item["text"],
            "pronunciation": item["pronunciation"],
            "case_sensitive": item.get("case_sensitive", False),
        }
        for item in items
    ]


@mcp.tool(
    annotations=_additive_tool("Create pronunciation dictionary"),
    description="""
        Create a pronunciation dictionary. Set `access` to `public` only after the
        user confirms sharing: anyone with the dictionary ID can then use it.
        """)
def create_pronunciation_dict(
    name: typing.Annotated[
        str,
        Field(description="Name of the pronunciation dictionary."),
    ],
    items: typing.Annotated[
        typing.Optional[typing.Sequence[PronunciationDictItemParams]],
        Field(description="Mappings of `text` to `pronunciation` (IPA or sounds-like). Optional `case_sensitive` (default false): when false, match every capitalization of `text` on Sonic 3.6."),
    ] = None,
    description: typing.Annotated[
        typing.Optional[str],
        Field(description="Description of the pronunciation dictionary."),
    ] = None,
    access: typing.Annotated[
        typing.Optional[typing.Literal["public", "private"]],
        Field(
            description="Who can use the dictionary. `private` (default) is your organization only; `public` is anyone with the dictionary ID."
        ),
    ] = None,
) -> dict[str, typing.Any]:
    return mcp_app.client.pronunciation_dicts.create(
        name=name,
        items=_pronunciation_dict_items_for_sdk(items) if items is not None else omit,
        description=description if description is not None else omit,
        access=access if access is not None else omit,
    ).model_dump(mode="json")


@mcp.tool(
    annotations=_read_only_tool("Get pronunciation dictionary"),
    description="""
        Get a pronunciation dictionary and its items by ID.
        """)
def get_pronunciation_dict(
    dict_id: typing.Annotated[
        str,
        Field(min_length=1, description="Pronunciation dictionary ID."),
    ],
) -> dict[str, typing.Any]:
    return mcp_app.client.pronunciation_dicts.retrieve(dict_id).model_dump(mode="json")


@mcp.tool(
    annotations=_destructive_tool("Update pronunciation dictionary"),
    description="""
        Update a pronunciation dictionary; omitted fields stay unchanged.
        Fetch it with `get_pronunciation_dict` before replacing its items.
        Set `access` to `public` to share it: any Cartesia user with its ID can then
        use it, for example from an external account. Set `private` to stop sharing.
        Confirm with the user before making a dictionary public.
        """)
def update_pronunciation_dict(
    dict_id: typing.Annotated[
        str,
        Field(min_length=1, description="The ID of the pronunciation dictionary to update."),
    ],
    name: typing.Annotated[
        typing.Optional[str],
        Field(description="New name for the pronunciation dictionary."),
    ] = None,
    items: typing.Annotated[
        typing.Optional[typing.Sequence[PronunciationDictItemParams]],
        Field(description="Complete replacement list of mappings; [] clears all items. Omit to preserve them. Optional `case_sensitive` defaults to false on each item."),
    ] = None,
    description: typing.Annotated[
        typing.Optional[str],
        Field(description="New description for the pronunciation dictionary."),
    ] = None,
    access: typing.Annotated[
        typing.Optional[typing.Literal["public", "private"]],
        Field(
            description="Who can use the dictionary. `private` is your organization only; `public` is anyone with the dictionary ID."
        ),
    ] = None,
) -> dict[str, typing.Any]:
    if name is None and items is None and description is None and access is None:
        raise ToolError(
            "At least one of `name`, `items`, `description`, or `access` must be provided."
        )
    kwargs: dict[str, typing.Any] = {}
    if name is not None:
        kwargs["name"] = name
    if items is not None:
        kwargs["items"] = _pronunciation_dict_items_for_sdk(items)
    if description is not None:
        kwargs["description"] = description
    if access is not None:
        kwargs["access"] = access
    return mcp_app.client.pronunciation_dicts.update(dict_id, **kwargs).model_dump(mode="json")


@mcp.tool(
    annotations=_destructive_tool("Delete pronunciation dictionary"),
    description="""
        Permanently delete a pronunciation dictionary and its mappings. Fetch it
        with `get_pronunciation_dict` and confirm its name with the user first.
        """)
def delete_pronunciation_dict(
    dict_id: typing.Annotated[
        str,
        Field(min_length=1, description="Pronunciation dictionary ID to delete."),
    ],
) -> DeletePronunciationDictResult:
    mcp_app.client.pronunciation_dicts.delete(dict_id)
    return DeletePronunciationDictResult(success=True)


@mcp.prompt(
    title="Generate and transcribe",
    description="Synthesize text with a Cartesia voice, then transcribe it back to check the output.",
)
def generate_and_transcribe(text: str, voice: str = "") -> str:
    voice_step = (
        f"Use `list_voices` with q={voice!r} to pick a voice."
        if voice
        else "Use `list_voices` to pick a suitable voice."
    )
    return (
        f"{voice_step}\n"
        f"Call `text_to_speech` with that voice_id, transcript={text!r}, and a wav output_format.\n"
        "Pass the returned `file_id` to `speech_to_text`, then compare the transcript to the "
        "input text and report any differences."
    )


@mcp.prompt(
    title="Clone and localize a voice",
    description="Clone a voice from an audio clip, then localize it to another language.",
)
def clone_and_localize(file_id: str, name: str, target_language: str) -> str:
    return (
        "Confirm with the user that this is their own voice or that the speaker consented.\n"
        f"Call `clone_voice` with file_id={file_id!r}, name={name!r}, and the clip's language.\n"
        "Call `list_accents` and choose an accent `id` for "
        f"{target_language!r} where `is_localizable` is true.\n"
        "Call `localize_voice` on the new voice with that accent, then generate a short "
        "sample with `text_to_speech` in the target language."
    )


def main():
    parser = argparse.ArgumentParser(description="Cartesia MCP server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http"],
        default="streamable-http" if _is_hosted else "stdio",
    )
    args = parser.parse_args()

    if args.transport == "streamable-http":
        start_output_directory_cleanup(OUTPUT_DIRECTORY)
        run_hosted(mcp)
        return

    if not CARTESIA_API_KEY:
        raise ValueError("CARTESIA_API_KEY is required for stdio transport")
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()

