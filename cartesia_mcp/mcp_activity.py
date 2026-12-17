"""Count orgs that get a successful tool call, per MCP client.

Two DogStatsD counters, each sent at most once per org and client:

- ``mcp.owners.activated``: the org's first successful tool call from this
  client (remembered for 400 days). The last step of the sign-in funnel that
  ``mcp.oauth.steps`` starts.
- ``mcp.owners.active``: the org's first successful tool call from this
  client on this UTC day, so a daily sum is daily active orgs per client.

Dedup keys live in the hosted OAuth store (Redis in production), so counts
hold across replicas and restarts. Org ids go only into store keys, never
into metric tags.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from cartesia_mcp.mcp_host_client import dogstatsd_mcp_client_tag
from cartesia_mcp.mcp_session_guard import _dogstatsd_send
from cartesia_mcp.oauth_store import oauth_store

logger = logging.getLogger("cartesia_mcp.mcp")

ACTIVATED_TTL_SECONDS = 400 * 24 * 3600
ACTIVE_TTL_SECONDS = 2 * 24 * 3600


def record_successful_tool_call(owner_id: str | None, mcp_client: str | None) -> None:
    if not owner_id:
        return
    client_tag = dogstatsd_mcp_client_tag(mcp_client)
    tags = [f"mcp_client:{client_tag}"]
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    try:
        first_ever = oauth_store.mark_first(
            f"activated:{owner_id}:{client_tag}", ttl_seconds=ACTIVATED_TTL_SECONDS
        )
        first_today = oauth_store.mark_first(
            f"active:{day}:{owner_id}:{client_tag}", ttl_seconds=ACTIVE_TTL_SECONDS
        )
    except Exception:  # noqa: BLE001 - analytics must never fail a tool call
        logger.warning("mcp_activity_store_failed", exc_info=True)
        return
    if first_ever:
        _dogstatsd_send("mcp.owners.activated", 1, "c", extra_tags=tags)
    if first_today:
        _dogstatsd_send("mcp.owners.active", 1, "c", extra_tags=tags)
