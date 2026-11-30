"""/mcp-claude for the Claude Connectors Directory, which bars AI audio generation.
Requests on it see only the Managed Agents tools and voice lookups; /mcp is unchanged."""

from __future__ import annotations

import functools
from typing import Any

from mcp.server.apps import EXTENSION_ID as APPS_EXTENSION_ID
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.shared.exceptions import MCPError
from mcp.types import CallToolResult, TextContent
from mcp_types import INVALID_PARAMS

from cartesia_mcp.branding import CLAUDE_SERVER_INSTRUCTIONS

CLAUDE_MCP_PATH = "/mcp-claude"

# Voice lookups let an agent pick its voice; speech generation and voice editing stay off.
_SHARED_TOOLS = frozenset({"list_voices", "get_voice"})
# Prompts, resources and the Apps extension are all speech features (TTS prompts and player).
_HIDDEN_LISTS = {
    "prompts/list": "prompts",
    "resources/list": "resources",
    "resources/templates/list": "resourceTemplates",
}
_HIDDEN_READS = frozenset({"prompts/get", "resources/read"})


@functools.cache
def claude_tool_names() -> frozenset[str]:
    from cartesia_mcp.mcp_app import mcp

    return frozenset(
        tool.name
        for tool in mcp._tool_manager.list_tools()
        if tool.fn.__module__ == "cartesia_mcp.agents" or tool.name in _SHARED_TOOLS
    )


def _on_claude_path(ctx: ServerRequestContext[Any, Any]) -> bool:
    request = ctx.request
    return request is not None and request.url.path.rstrip("/") == CLAUDE_MCP_PATH


async def claude_path_middleware(
    ctx: ServerRequestContext[Any, Any], call_next: CallNext
) -> HandlerResult:
    if not _on_claude_path(ctx):
        return await call_next(ctx)
    params = ctx.params or {}
    if ctx.method == "tools/call" and params.get("name") not in claude_tool_names():
        # Same result /mcp returns for a tool it doesn't have.
        return CallToolResult(
            content=[TextContent(type="text", text=f"Unknown tool: {params.get('name')}")],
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
        allowed = claude_tool_names()
        return {**result, "tools": [t for t in result["tools"] if t["name"] in allowed]}
    if ctx.method in _HIDDEN_LISTS:
        return {**result, _HIDDEN_LISTS[ctx.method]: []}
    return result
