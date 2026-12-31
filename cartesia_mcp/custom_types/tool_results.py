import typing


class DeleteVoiceResult(typing.TypedDict):
    success: bool


class GeneratedAudioResult(typing.TypedDict, total=False):
    """Audio delivery fields for `text_to_speech`.

    Fields are optional because `save=false` is local-only. Optional string
    fields must be nullable: FastMCP dumps unset TypedDict keys as ``None``.

    The request-echo fields (`transcript`, `voice_id`, …) are only returned to
    clients that support MCP Apps; they let the player rebuild the request.
    """

    file_id: str | None
    download_url: str | None
    download_url_error: str | None
    file_path: str | None
    transcript: str | None
    voice_id: str | None
    model_id: str | None
    language: str | None
    accent: str | None
    emotion: str | None
    speed: float | None
    volume: float | None
    duration: float | None
    pronunciation_dict_id: str | None
    output_format: dict[str, typing.Any] | None
    cartesia_version: str | None
    words: list[dict[str, typing.Any]] | None


class DownloadedFileResult(typing.TypedDict):
    """Result of `download_file` / cloud file delivery.

    Hosted MCP omits `file_path`: it returns the link without copying the file.
    When a local server cannot mint the link, `download_url_error` replaces
    `download_url`. All three must be nullable so FastMCP structured output still
    validates.
    """

    file_id: str
    file_path: typing.NotRequired[str | None]
    filename: str
    download_url: typing.NotRequired[str | None]
    download_url_error: typing.NotRequired[str | None]


class CreateFileUploadResult(typing.TypedDict):
    upload_id: str
    file_id: str
    upload_command: str
    method: str
    url: str
    headers: dict[str, str]
    expires_at: str


class ListVoicesResult(typing.TypedDict):
    """Paginated voice list returned by `list_voices`.

    `next_page` is omitted when there is no further page. It stays nullable in the
    JSON Schema so clients that send ``None`` instead of omitting it still validate.
    """

    data: typing.List[typing.Any]
    has_more: bool
    next_page: typing.NotRequired[str | None]
