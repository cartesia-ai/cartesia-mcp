"""Serves the inline cards (MCP Apps) built from `ui/`."""

from __future__ import annotations

import typing
from pathlib import Path
from uuid import uuid4

from mcp.server.apps import APP_MIME_TYPE, Apps, ResourceCsp, ResourcePermissions
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.server.mcpserver.resources import FileResource

_STATIC = Path(__file__).resolve().parent / "static"
CARD_TOOLS = frozenset({"get_voice", "preview_agent", "text_to_speech"})


def add_card(
    apps: Apps,
    uri: str,
    *,
    name: str,
    title: str,
    description: str,
    csp: ResourceCsp,
    permissions: ResourcePermissions,
    prefers_border: bool,
) -> None:
    """Serve `static/<file>` at `ui://cartesia/<file>`.

    The file is read on each request, so rebuilding `ui/` needs no server restart.
    """
    apps.add_resource(
        FileResource(
            uri=uri,
            path=_STATIC / uri.rsplit("/", 1)[-1],
            encoding="utf-8",
            name=name,
            title=title,
            description=description,
            mime_type=APP_MIME_TYPE,
            meta={
                "ui": {
                    "csp": csp.model_dump(by_alias=True, exclude_none=True),
                    "permissions": permissions.model_dump(by_alias=True, exclude_none=True),
                    "prefersBorder": prefers_border,
                }
            },
        )
    )


def card_meta(uri: str) -> dict[str, typing.Any]:
    """Tool `_meta` that opens the card at `uri` with the tool's result."""
    return {
        "ui": {"resourceUri": uri},
        # Older hosts read this key.
        "ui/resourceUri": uri,
    }


async def card_session_middleware(
    ctx: ServerRequestContext[typing.Any, typing.Any], call_next: CallNext
) -> HandlerResult:
    """Give each card its own ID. Without one, Codex hides all but a turn's last card from a tool."""
    result = await call_next(ctx)
    if ctx.method != "tools/call" or not isinstance(result, dict):
        return result
    if (ctx.params or {}).get("name") in CARD_TOOLS and not result.get("isError"):
        meta = result.get("_meta") or {}
        result["_meta"] = {**meta, "openai/widgetSessionId": str(uuid4())}
    return result
