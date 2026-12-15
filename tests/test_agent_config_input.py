"""Agent config fields the SDK doesn't type yet still reach the API through MCP validation."""

from __future__ import annotations

import asyncio
import json

import pytest
from conftest import Api
from mcp.server.mcpserver.exceptions import ToolError

import cartesia_mcp.server as server

AGENT = {
    "id": "agent_1",
    "name": "Support",
    "description": None,
    "created_at": "2026-08-28T18:33:03Z",
    "updated_at": "2026-08-28T18:33:03Z",
    "config": {},
    "version": {"id": "av_1", "created_at": "2026-08-28T18:33:03Z"},
}

CONSENT = {
    "name": "recording_consent",
    "condition": "Before asking for personal information",
    "text": "This call may be recorded for quality and training purposes. Is that okay?",
}


def _call(tool: str, arguments: dict) -> None:
    asyncio.run(server.mcp.call_tool(tool, arguments))


def _sent_system_tools(api: Api) -> dict:
    return json.loads(api.last.content)["config"]["system_tools"]


@pytest.mark.parametrize("tool", ["create_agent", "update_agent"])
def test_input_schema_advertises_say_verbatim(tool: str) -> None:
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    assert "say_verbatim" in json.dumps(tools[tool].input_schema)


def test_create_agent_sends_say_verbatim(api: Api) -> None:
    api.on("POST", "/v1/agents", AGENT)
    say_verbatim = {"description": None, "interruptions": "respond_after", "messages": [CONSENT]}

    _call(
        "create_agent",
        {"name": "Support", "config": {"system_tools": {"end_call": {}, "say_verbatim": say_verbatim}}},
    )

    assert _sent_system_tools(api) == {"end_call": {}, "say_verbatim": say_verbatim}


@pytest.mark.parametrize(
    "say_verbatim",
    [
        {"messages": [CONSENT], "interruptions": "ignore"},
        {"interruptions": "ignore"},
        None,
    ],
    ids=["replace-messages", "keep-saved-messages", "disable"],
)
def test_update_agent_sends_say_verbatim(api: Api, say_verbatim: dict | None) -> None:
    api.on("PATCH", "/v1/agents/agent_1", AGENT)

    _call("update_agent", {"agent_id": "agent_1", "config": {"system_tools": {"say_verbatim": say_verbatim}}})

    assert _sent_system_tools(api) == {"say_verbatim": say_verbatim}


@pytest.mark.parametrize(
    ("tool", "say_verbatim"),
    [
        ("create_agent", {"interruptions": "ignore"}),
        ("update_agent", {"messages": []}),
        ("update_agent", {"messages": [CONSENT] * 6}),
        ("update_agent", {"messages": [{**CONSENT, "name": "Recording consent"}]}),
        ("update_agent", {"messages": [{**CONSENT, "text": ""}]}),
        ("update_agent", {"messages": [CONSENT], "interruptions": "allow"}),
    ],
    ids=["create-without-messages", "empty", "too-many", "bad-name", "empty-text", "bad-interruptions"],
)
def test_invalid_say_verbatim_does_not_reach_api(api: Api, tool: str, say_verbatim: dict) -> None:
    arguments = {"config": {"system_tools": {"say_verbatim": say_verbatim}}}
    arguments |= {"name": "Support"} if tool == "create_agent" else {"agent_id": "agent_1"}

    with pytest.raises(ToolError, match="say_verbatim"):
        _call(tool, arguments)
    assert api.requests == []
