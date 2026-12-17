"""Count orgs that get a successful tool call, per MCP client.

Two DogStatsD counters, each sent at most once per org and client:

- ``mcp.owners.activated``: the org's first successful tool call from this
  client (remembered for 400 days). The last step of the sign-in funnel that
  ``mcp.oauth.steps`` starts.
- ``mcp.owners.active``: the org's first successful tool call from this
  client on this UTC day, so a daily sum is daily active orgs per client.

Per user and client, the first successful tool call ever (``first_tool_call``)
and the first on each UTC day (``active_day``) are also reported to the
product backend (``POST /mcp/activity``) with the caller's region, which
sends them to Mixpanel under the same consent rule as the browser. That gives
activation and retention per experiment cohort.

Dedup keys live in the hosted OAuth store (Redis in production), so counts
hold across replicas and restarts. Org ids go only into store keys, never
into metric tags.
"""

from __future__ import annotations

import logging
import threading
from datetime import UTC, datetime

import httpx

from cartesia_mcp.hosted import activity_url, internal_secret
from cartesia_mcp.mcp_host_client import dogstatsd_mcp_client_tag
from cartesia_mcp.mcp_session_guard import _dogstatsd_send
from cartesia_mcp.oauth_store import oauth_store

logger = logging.getLogger("cartesia_mcp.mcp")

ACTIVATED_TTL_SECONDS = 400 * 24 * 3600
ACTIVE_TTL_SECONDS = 2 * 24 * 3600


def _post_activity(body: dict[str, str], secret: str) -> None:
    try:
        httpx.post(
            activity_url(),
            json=body,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=5.0,
        ).raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("mcp_activity_post_failed: %s", type(exc).__name__)


def report_user_activity(
    activity: str,
    user_id: str,
    owner_id: str,
    client_tag: str,
    tool: str,
    region: str | None,
) -> None:
    """Report to the backend off the request path; failures are only logged."""
    secret = internal_secret()
    if secret is None:
        return
    body = {
        "activity": activity,
        "user_id": user_id,
        "owner_id": owner_id,
        "mcp_client": client_tag,
        "tool": tool,
    }
    if region is not None:
        body["region"] = region
    threading.Thread(target=_post_activity, args=(body, secret), daemon=True).start()


def record_successful_tool_call(
    owner_id: str | None,
    mcp_client: str | None,
    *,
    user_id: str | None = None,
    tool: str | None = None,
    region: str | None = None,
) -> None:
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
        first_for_user = bool(user_id) and oauth_store.mark_first(
            f"activated-user:{user_id}:{client_tag}",
            ttl_seconds=ACTIVATED_TTL_SECONDS,
        )
        first_today_for_user = bool(user_id) and oauth_store.mark_first(
            f"active-user:{day}:{user_id}:{client_tag}",
            ttl_seconds=ACTIVE_TTL_SECONDS,
        )
    except Exception:  # noqa: BLE001 - analytics must never fail a tool call
        logger.warning("mcp_activity_store_failed", exc_info=True)
        return
    if first_ever:
        _dogstatsd_send("mcp.owners.activated", 1, "c", extra_tags=tags)
    if first_today:
        _dogstatsd_send("mcp.owners.active", 1, "c", extra_tags=tags)
    if user_id:
        for activity, first in (
            ("first_tool_call", first_for_user),
            ("active_day", first_today_for_user),
        ):
            if first:
                report_user_activity(
                    activity, user_id, owner_id, client_tag, tool or "other", region
                )
