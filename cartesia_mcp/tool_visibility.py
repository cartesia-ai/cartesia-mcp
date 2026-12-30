"""Visibility of admin-only and hosted-only MCP tools."""

from __future__ import annotations

from cartesia_mcp.credentials import (
    hosted_mode_configured,
    resolve_admin_api_credential,
)

ADMIN_ONLY_TOOLS = frozenset({"get_credit_usage", "get_agent_usage"})
# A local server reads the user's files through `file_path`.
HOSTED_ONLY_TOOLS = frozenset({"create_file_upload"})


def admin_tools_available() -> bool:
    return resolve_admin_api_credential() is not None


def is_tool_visible(tool_name: str) -> bool:
    if tool_name in ADMIN_ONLY_TOOLS:
        return admin_tools_available()
    if tool_name in HOSTED_ONLY_TOOLS:
        return hosted_mode_configured()
    return True
