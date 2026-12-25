"""Inline MCP App that previews a Managed Agent draft with a browser call."""

from __future__ import annotations

from importlib import resources
from typing import Annotated
from uuid import uuid4

from cartesia.types.agents.session_create_websocket_params import ConfigOverrides
from mcp.server.apps import Apps, ResourceCsp, ResourcePermissions
from mcp.types import CallToolResult, TextContent
from pydantic import ConfigDict, Field, with_config

from cartesia_mcp.branding import playground_agent_url

DRAFT_PREVIEW_URI = "ui://cartesia/draft-preview.html"
_PREVIEW_LABELS = {
    "initial_message": "Introduction",
    "initial_message_interruptions": "Introduction interruptions",
    "instructions": "System prompt",
    "model": "Model",
    "temperature": "Temperature",
    "audio": "Audio",
    "language": "Language",
    "tools": "Tools",
    "system_tools": "System tools",
    "knowledge_base_folders": "Knowledge base folders",
    "knowledge_base_documents": "Knowledge base documents",
    "speculative_generation": "Speculative generation",
}

AgentId = Annotated[
    str,
    Field(
        pattern=r"^agent_[A-Za-z0-9_-]+$",
        max_length=128,
        description="Managed Agent ID.",
    ),
]


# Without "forbid", unsupported edits are dropped and the call tests the wrong draft.
@with_config(ConfigDict(extra="forbid"))
class PreviewOverrides(ConfigOverrides, total=False):
    pass


Overrides = Annotated[
    PreviewOverrides | None,
    Field(
        description=(
            "Unpublished edits that affect only the test call. Only the fields in this schema can be "
            "previewed. Other settings, such as the model or tools, must be published before they can be "
            "tested. See https://docs.cartesia.ai/line/integrations/websocket-api#connect-from-a-browser"
        )
    ),
]
Variables = Annotated[
    dict[str, str | float | int | bool] | None,
    Field(description="Sample template variable values for this preview."),
]


def load_draft_preview_html() -> str:
    """Return the bundled card HTML from package data."""
    return (
        resources.files("cartesia_mcp")
        .joinpath("static/draft-preview.html")
        .read_text(encoding="utf-8")
    )


def add_draft_preview_resource(apps: Apps) -> None:
    apps.add_html_resource(
        DRAFT_PREVIEW_URI,
        load_draft_preview_html(),
        name="cartesia-draft-preview",
        title="Draft preview",
        description="Inline browser call with a Managed Agent draft.",
        csp=ResourceCsp(connect_domains=["wss://api.cartesia.ai"]),
        permissions=ResourcePermissions(microphone={}, clipboard_write={}),
        prefers_border=False,
    )


def draft_preview_result(
    agent_id: str,
    agent_name: str,
    config_overrides: Overrides,
    dynamic_variables: Variables,
) -> CallToolResult:
    url = playground_agent_url(agent_id)
    changes = [
        {
            "id": key,
            "label": _PREVIEW_LABELS.get(key, key.replace("_", " ").capitalize()),
            "included": True,
        }
        for key in (config_overrides or {})
    ]
    if dynamic_variables:
        changes.append(
            {"id": "dynamic_variables", "label": "Variables", "included": True}
        )
    return CallToolResult(
        content=[
            TextContent(
                type="text",
                text=f"Draft preview for {agent_name}. Select Preview in the card to start a call. Open in Playground: {url}",
            )
        ],
        structured_content={
            "agentId": agent_id,
            "agentName": agent_name,
            "playgroundUrl": url,
            "changes": changes,
        },
        _meta={
            "configOverrides": config_overrides or {},
            "dynamicVariables": dynamic_variables or {},
            # Without its own ID, Codex hides all but a turn's last card from this tool.
            "openai/widgetSessionId": str(uuid4()),
        },
    )
