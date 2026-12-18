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
hold across replicas and restarts. A user's key is released when its report
fails, so a later call sends it again. Org ids go only into store keys, never
into metric tags.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial

import httpx

from cartesia_mcp.hosted import activity_url, internal_secret
from cartesia_mcp.mcp_host_client import dogstatsd_mcp_client_tag
from cartesia_mcp.mcp_session_guard import report_owner_activity
from cartesia_mcp.oauth_store import oauth_store

logger = logging.getLogger("cartesia_mcp.mcp")

ACTIVATED_TTL_SECONDS = 400 * 24 * 3600
ACTIVE_TTL_SECONDS = 2 * 24 * 3600


def _post_activity(body: dict[str, str], secret: str, claim: str) -> None:
    try:
        httpx.post(
            activity_url(),
            json=body,
            headers={"Authorization": f"Bearer {secret}"},
            timeout=5.0,
        ).raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("mcp_activity_post_failed: %s", type(exc).__name__)
        try:
            oauth_store.release_first(claim)
        except Exception:  # noqa: BLE001 - analytics must never raise
            logger.warning("mcp_activity_store_failed", exc_info=True)


def report_user_activity(
    activity: str,
    user_id: str,
    owner_id: str,
    client_tag: str,
    tool: str,
    region: str | None,
    *,
    secret: str,
    claim: str,
) -> None:
    """Report to the backend off the request path; a failure releases ``claim``."""
    body = {
        "activity": activity,
        "user_id": user_id,
        "owner_id": owner_id,
        "mcp_client": client_tag,
        "tool": tool,
    }
    if region is not None:
        body["region"] = region
    threading.Thread(
        target=_post_activity, args=(body, secret, claim), daemon=True
    ).start()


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
    day = datetime.now(UTC).strftime("%Y-%m-%d")
    # Without the secret nothing can be reported, so don't use up the user's keys.
    secret = internal_secret() if user_id else None
    reports: list[Callable[[], None]] = []
    try:
        # A call already seen today rules out the first ever, so the 400-day key
        # is only checked on a day's first call.
        first_today = oauth_store.mark_first(
            f"active:{day}:{owner_id}:{client_tag}", ttl_seconds=ACTIVE_TTL_SECONDS
        )
        first_ever = first_today and oauth_store.mark_first(
            f"activated:{owner_id}:{client_tag}", ttl_seconds=ACTIVATED_TTL_SECONDS
        )
        if user_id and secret:
            day_claim = f"active-user:{day}:{user_id}:{client_tag}"
            ever_claim = f"activated-user:{user_id}:{client_tag}"
            report = partial(
                report_user_activity,
                user_id=user_id,
                owner_id=owner_id,
                client_tag=client_tag,
                tool=tool or "other",
                region=region,
                secret=secret,
            )
            if oauth_store.mark_first(day_claim, ttl_seconds=ACTIVE_TTL_SECONDS):
                if oauth_store.mark_first(
                    ever_claim, ttl_seconds=ACTIVATED_TTL_SECONDS
                ):
                    reports.append(partial(report, "first_tool_call", claim=ever_claim))
                reports.append(partial(report, "active_day", claim=day_claim))
    except Exception:  # noqa: BLE001 - analytics must never fail a tool call
        logger.warning("mcp_activity_store_failed", exc_info=True)
        return
    if first_ever:
        report_owner_activity("activated", client_tag)
    if first_today:
        report_owner_activity("active", client_tag)
    for report in reports:
        report()
