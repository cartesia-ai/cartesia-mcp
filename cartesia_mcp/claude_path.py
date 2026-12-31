"""/mcp-claude for the Claude Connectors Directory, which bars AI audio generation.
Requests on it see only the tools in CLAUDE_TOOLS; /mcp is unchanged."""

from __future__ import annotations

from typing import Any

from mcp.server.apps import EXTENSION_ID as APPS_EXTENSION_ID
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.shared.exceptions import MCPError
from mcp.types import CallToolResult, TextContent
from mcp_types import INVALID_PARAMS

from cartesia_mcp.branding import CLAUDE_SERVER_INSTRUCTIONS
from cartesia_mcp.claude_tools import CLAUDE_TOOLS

CLAUDE_MCP_PATH = "/mcp-claude"

# Prompts, resources and the Apps extension are all speech features (TTS prompts and player).
_HIDDEN_LISTS = {
    "prompts/list": "prompts",
    "resources/list": "resources",
    "resources/templates/list": "resourceTemplates",
}
_HIDDEN_READS = frozenset({"prompts/get", "resources/read"})


def _without_ui_meta(tool: dict[str, Any]) -> dict[str, Any]:
    """Apps isn't advertised here, so a tool must not point at a UI resource."""
    meta = tool.get("_meta")
    if not isinstance(meta, dict) or not ({"ui", "ui/resourceUri"} & meta.keys()):
        return tool
    rest = {k: v for k, v in meta.items() if k not in ("ui", "ui/resourceUri")}
    trimmed = {k: v for k, v in tool.items() if k != "_meta"}
    return {**trimmed, "_meta": rest} if rest else trimmed


def _on_claude_path(ctx: ServerRequestContext[Any, Any]) -> bool:
    request = ctx.request
    return request is not None and request.url.path.rstrip("/") == CLAUDE_MCP_PATH


async def claude_path_middleware(
    ctx: ServerRequestContext[Any, Any], call_next: CallNext
) -> HandlerResult:
    if not _on_claude_path(ctx):
        return await call_next(ctx)
    name = (ctx.params or {}).get("name")
    # Runs before params validation; a non-string name is left for the SDK to reject.
    if ctx.method == "tools/call" and isinstance(name, str) and name not in CLAUDE_TOOLS:
        # Same result /mcp returns for a tool it doesn't have.
        return CallToolResult(
            content=[TextContent(type="text", text=f"Unknown tool: {name}")],
            is_error=True,
        )
    if ctx.method in _HIDDEN_READS:
        raise MCPError(code=INVALID_PARAMS, message=f"Not available on {CLAUDE_MCP_PATH}")

    result = await call_next(ctx)
    if not isinstance(result, dict):
        return result
    if ctx.method in ("initialize", "server/discover"):
        capabilities = result.get("capabilities", {})
        extensions = {
            key: value
            for key, value in capabilities.get("extensions", {}).items()
            if key != APPS_EXTENSION_ID
        }
        return {
            **result,
            "instructions": CLAUDE_SERVER_INSTRUCTIONS,
            "capabilities": {**capabilities, "extensions": extensions},
        }
    if ctx.method == "tools/list":
        return {
            **result,
            "tools": [_without_ui_meta(t) for t in result["tools"] if t["name"] in CLAUDE_TOOLS],
        }
    if ctx.method in _HIDDEN_LISTS:
        return {**result, _HIDDEN_LISTS[ctx.method]: []}
    return result
