"""Cartesia API errors reach the agent as actionable tool errors."""

from __future__ import annotations

import asyncio
import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

import cartesia_mcp.server as server


def _tool_error(tool_name: str, arguments: dict) -> tuple[str, dict]:
    with pytest.raises(ToolError) as excinfo:
        asyncio.run(server.mcp.call_tool(tool_name, arguments))
    message = str(excinfo.value)
    return message, json.loads(message[message.index("{") :])


def test_create_agent_reports_description_over_limit(api):
    body = {
        "request_id": "req_desc",
        "title": "Invalid request",
        "message": "✖ Too big: expected string to have <=200 characters\n  → at description",
    }
    api.on("POST", "/v1/agents", body, status=400)
    message, error = _tool_error(
        "create_agent", {"name": "Support", "description": "x" * 201}
    )
    assert error == {"status": 400, **body}
    assert "sk_test" not in message


def test_server_error_stays_generic(api):
    api.on(
        "GET",
        "/voices",
        {"request_id": "req_2", "message": "db timeout at shard 7"},
        status=500,
    )
    _, error = _tool_error("list_voices", {})
    assert error == {
        "status": 500,
        "message": "Cartesia API error, not caused by your input. Retry once.",
        "request_id": "req_2",
    }
