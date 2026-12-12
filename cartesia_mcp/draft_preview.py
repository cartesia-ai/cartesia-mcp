"""Serve the Draft Preview UI from the same deployment that builds Playground."""

from __future__ import annotations

from typing import Annotated

import httpx
from mcp.server.apps import APP_MIME_TYPE, Apps, ResourceCsp, ResourcePermissions
from mcp.server.mcpserver.resources import FunctionResource
from mcp.types import CallToolResult, TextContent
from pydantic import Field, JsonValue

from cartesia_mcp.branding import PLAYGROUND_URL, playground_agent_url

DRAFT_PREVIEW_URI = "ui://cartesia/draft-preview-v1.html"
_BUNDLE_URL = f"{PLAYGROUND_URL}/mcp/draft-preview-v1/index.html"
_MAX_BUNDLE_BYTES = 4 * 1024 * 1024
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
Overrides = Annotated[
    dict[str, JsonValue] | None,
    Field(
        description="Unpublished edits in the Cartesia AgentSessionConfig shape. They affect only the test call."
    ),
]
Variables = Annotated[
    dict[str, str | float | int | bool] | None,
    Field(description="Sample template variable values for this preview."),
]


async def load_draft_preview_html() -> str:
    # Fixed first-party origin and versioned path. Credentials and cookies stay
    # on the MCP server. A new resource read follows the live Playground build.
    async with httpx.AsyncClient(timeout=5.0) as client:
        async with client.stream(
            "GET", _BUNDLE_URL, headers={"Accept": "text/html"}
        ) as response:
            response.raise_for_status()
            if not response.headers.get("content-type", "").startswith("text/html"):
                raise RuntimeError(
                    "Playground returned an invalid Draft Preview resource"
                )
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > _MAX_BUNDLE_BYTES:
                    raise RuntimeError("Draft Preview resource exceeds its size limit")
    if b'<meta name="cartesia-mcp-app" content="draft-preview-v1"' not in body:
        raise RuntimeError("Playground returned an unexpected Draft Preview resource")
    return body.decode("utf-8")


def add_draft_preview_resource(apps: Apps) -> None:
    apps.add_resource(
        FunctionResource(
            uri=DRAFT_PREVIEW_URI,
            name="cartesia-draft-preview",
            title="Draft preview",
            mime_type=APP_MIME_TYPE,
            fn=load_draft_preview_html,
            meta={
                "ui": {
                    "csp": ResourceCsp(
                        connect_domains=["wss://api.cartesia.ai"]
                    ).model_dump(by_alias=True, exclude_none=True),
                    "permissions": ResourcePermissions(microphone={}).model_dump(
                        by_alias=True, exclude_none=True
                    ),
                    "prefersBorder": False,
                }
            },
        )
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
        },
    )
