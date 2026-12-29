"""Inline MCP App that previews a Managed Agent with a browser call."""

from __future__ import annotations

from hashlib import sha256
from importlib import resources
from typing import Annotated, Any
from uuid import uuid4

from cartesia.types.agents.session_create_websocket_params import ConfigOverrides
from mcp.server.apps import Apps, ResourceCsp, ResourcePermissions
from mcp.server.context import CallNext, HandlerResult, ServerRequestContext
from mcp.types import CallToolResult, TextContent
from pydantic import ConfigDict, Field, with_config

from cartesia_mcp.branding import playground_agent_url
from cartesia_mcp.hosted import mcp_resource_url
from cartesia_mcp.mcp_host_client import durable_host_client_key, resolve_host_client

MANAGED_AGENT_PREVIEW_URI = "ui://cartesia/managed-agent-preview.html"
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


def load_managed_agent_preview_html() -> str:
    """Return the bundled card HTML from package data."""
    return (
        resources.files("cartesia_mcp")
        .joinpath("static/managed-agent-preview.html")
        .read_text(encoding="utf-8")
    )


def add_managed_agent_preview_resource(apps: Apps) -> None:
    apps.add_html_resource(
        MANAGED_AGENT_PREVIEW_URI,
        load_managed_agent_preview_html(),
        name="cartesia-managed-agent-preview",
        title="Managed Agent preview",
        description="Inline browser call with a Managed Agent, with any unpublished edits applied.",
        csp=ResourceCsp(connect_domains=["wss://api.cartesia.ai"]),
        permissions=ResourcePermissions(microphone={}, clipboard_write={}),
        prefers_border=False,
    )


def _is_claude(ctx: ServerRequestContext[Any, Any]) -> bool:
    # Claude rejects the address from a local stdio server, which has no HTTP request.
    if ctx.request is None:
        return False
    if ctx.session.client_params is not None:
        client = ctx.session.client_params.client_info
    else:
        client = resolve_host_client(
            credential_key=durable_host_client_key(ctx.request)
        )
    if client is None:
        return False
    name = client.name.lower()
    return "claude" in name or "anthropic" in name


async def claude_card_domain_middleware(
    ctx: ServerRequestContext[Any, Any], call_next: CallNext
) -> HandlerResult:
    """Give Claude the card address it needs to allow the microphone. Other apps use `domain` differently."""
    result = await call_next(ctx)
    if ctx.method != "resources/read" or not isinstance(result, dict):
        return result
    [content] = result["contents"]
    if content["uri"] == MANAGED_AGENT_PREVIEW_URI and _is_claude(ctx):
        # Claude shows an error unless this hashes the exact connector URL.
        url_hash = sha256(mcp_resource_url().encode()).hexdigest()[:32]
        content["_meta"]["ui"]["domain"] = f"{url_hash}.claudemcpcontent.com"
    return result


def managed_agent_preview_result(
    agent_id: str,
    agent_name: str,
    config_overrides: Overrides,
    dynamic_variables: Variables,
    *,
    shows_card: bool,
) -> CallToolResult:
    url = playground_agent_url(agent_id)
    # Some apps show cards without reporting support, so this text must not rule one out.
    text = (
        f"Nothing was published. The user can talk to the published version of {agent_name} "
        f"in the Playground, without any proposed edits: {url}"
    )
    if shows_card:
        text = (
            f"Preview of {agent_name} is ready. "
            "The user can select Preview in the card to start a call."
        )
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
        content=[TextContent(type="text", text=text)],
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
