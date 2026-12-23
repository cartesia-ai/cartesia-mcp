"""Cartesia MCP server with session-aware tool listing."""

from __future__ import annotations

import functools
import inspect
import json
from collections.abc import Callable
from typing import Any

from cartesia import APIConnectionError, APIStatusError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import Icon, ToolAnnotations
from mcp.types import Tool as MCPTool

from cartesia_mcp.credentials import get_mcp_oauth_bearer
from cartesia_mcp.mcp_session_guard import report_upstream_error
from cartesia_mcp.offload_sync import offload_sync_callable
from cartesia_mcp.tool_visibility import is_tool_visible

# A basic auth `password` is an object holding a `secret_value`, so only strings are dropped.
_SECRET_FIELDS = frozenset({"secret_value", "password"})

_FIXED_STATUS_MESSAGES = {
    401: "The Cartesia API key is invalid. Do not retry; ask the user to check their API key.",
    403: "The Cartesia API key lacks permission for this request. Do not retry; tell the user.",
    429: "Rate limited by the Cartesia API. Wait, then retry.",
}

_HOSTED_401_MESSAGE = (
    "A Cartesia API key for this MCP session is invalid or revoked. Do not retry; "
    "ask the user to reconnect Cartesia MCP from their client."
)

_SERVER_ERROR_MESSAGE = "Cartesia API error, not caused by your input. Retry once."

_CONNECTION_ERROR_MESSAGE = "Could not reach the Cartesia API. If this tool creates or changes something, it may have succeeded: check before retrying."


def _api_status_error_message(
    exc: APIStatusError, *, hosted_oauth_session: bool = False
) -> str:
    """Only the status and named API body fields go out, never the request or headers."""
    body = exc.body if isinstance(exc.body, dict) else {}
    status = exc.status_code
    if status in _FIXED_STATUS_MESSAGES or status >= 500:
        message = _FIXED_STATUS_MESSAGES.get(status, _SERVER_ERROR_MESSAGE)
        if status == 401 and hosted_oauth_session:
            message = _HOSTED_401_MESSAGE
        error = {
            "status": status,
            "message": message,
        }
        api_fields = ("request_id",)
    else:
        error = {"status": status}
        api_fields = ("title", "message", "error_code", "request_id")
    error.update((key, body[key]) for key in api_fields if body.get(key))
    return json.dumps(error, ensure_ascii=False)


def _api_errors_as_tool_errors(
    fn: Callable[..., Any], tool_name: str | None = None
) -> Callable[..., Any]:
    name = tool_name or getattr(fn, "__name__", "other")

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except APIStatusError as exc:
            body = exc.body if isinstance(exc.body, dict) else {}
            error_code = body.get("error_code")
            report_upstream_error(
                name,
                exc.status_code,
                error_code=error_code if isinstance(error_code, str) else None,
            )
            # Reconnect validates the remembered standard key. A tool's 401 may
            # come from an admin key or an older session, so never mutate the cache here.
            hosted_oauth_session = (
                exc.status_code == 401 and get_mcp_oauth_bearer() is not None
            )
            raise ToolError(
                _api_status_error_message(
                    exc, hosted_oauth_session=hosted_oauth_session
                )
            ) from exc
        except APIConnectionError as exc:
            report_upstream_error(name, None)
            raise ToolError(_CONNECTION_ERROR_MESSAGE) from exc

    return wrapper


def compact_output_schema(schema: Any, *, keep_enums: bool = False) -> Any:
    """Drop titles and string enums from a schema; output clients only need the shape.

    Input schemas pass `keep_enums=True`: there the enum is the list of valid values.

    Output enums (accent ids, language codes) add kilobytes to every tool listing and
    reject values the API adds before the SDK catches up.

    Secret string fields are dropped too: credentials are added in the Playground, not tool calls.
    """
    if isinstance(schema, list):
        return [compact_output_schema(item, keep_enums=keep_enums) for item in schema]
    if not isinstance(schema, dict):
        return schema
    out: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "title" and isinstance(value, str):
            continue
        if key == "enum" and schema.get("type") == "string" and not keep_enums:
            continue
        if key in ("properties", "$defs") and isinstance(value, dict):
            out[key] = {
                name: compact_output_schema(sub, keep_enums=keep_enums)
                for name, sub in value.items()
                if not (name in _SECRET_FIELDS and sub.get("type") == "string")
            }
        else:
            out[key] = compact_output_schema(value, keep_enums=keep_enums)
    for key in ("anyOf", "oneOf"):
        if key in out:
            unique: list[Any] = []
            for alt in out[key]:
                if alt not in unique:
                    unique.append(alt)
            if len(unique) == 1 and isinstance(unique[0], dict):
                del out[key]
                out.update(unique[0])
            else:
                out[key] = unique
    return out


def inline_top_level_property_refs(schema: Any) -> Any:
    """Copy `$defs` targets onto top-level properties that are `$ref`-only.

    Directory scanners require each tool parameter to declare `type`. A property
    that is only `{"$ref": "#/$defs/..."}` fails that check even when the def has
    `type`. Nested refs inside `$defs` stay as refs.
    """
    if not isinstance(schema, dict):
        return schema
    defs = schema.get("$defs")
    props = schema.get("properties")
    if not isinstance(defs, dict) or not isinstance(props, dict):
        return schema
    out_props: dict[str, Any] = {}
    changed = False
    for name, prop in props.items():
        if (
            isinstance(prop, dict)
            and "type" not in prop
            and isinstance(prop.get("$ref"), str)
            and prop["$ref"].startswith("#/$defs/")
        ):
            def_name = prop["$ref"].removeprefix("#/$defs/")
            target = defs.get(def_name)
            if isinstance(target, dict) and "type" in target:
                inlined = {**target}
                for key, value in prop.items():
                    if key != "$ref":
                        inlined[key] = value
                out_props[name] = inlined
                changed = True
                continue
        out_props[name] = prop
    if not changed:
        return schema
    return {**schema, "properties": out_props}


class CartesiaMCP(MCPServer):
    def add_tool(
        self,
        fn: Any,
        name: str | None = None,
        title: str | None = None,
        description: str | None = None,
        annotations: ToolAnnotations | None = None,
        icons: list[Icon] | None = None,
        meta: dict[str, Any] | None = None,
        structured_output: bool | None = None,
    ) -> None:
        # Sync SDK tools must not block uvicorn's event loop (Render /health).
        super().add_tool(
            offload_sync_callable(_api_errors_as_tool_errors(fn, name)),
            name=name,
            title=title,
            description=inspect.cleandoc(description) if description else description,
            annotations=annotations,
            icons=icons,
            meta=meta,
            structured_output=structured_output,
        )

    async def list_tools(self) -> list[MCPTool]:
        tools = await super().list_tools()
        return [
            tool.model_copy(
                update={
                    "input_schema": inline_top_level_property_refs(
                        compact_output_schema(tool.input_schema, keep_enums=True)
                    ),
                    "output_schema": compact_output_schema(tool.output_schema),
                }
            )
            for tool in tools
            if is_tool_visible(tool.name)
        ]
