"""Cap concurrent Streamable HTTP MCP sessions on the hosted server."""

from __future__ import annotations

import json
import logging
import os
import re
import socket
import time
import typing
from collections.abc import Awaitable, Callable
from urllib.parse import urlparse

from mcp.server.streamable_http import MCP_SESSION_ID_HEADER
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from cartesia_mcp.mcp_host_client import (
    dogstatsd_mcp_client_tag,
    forget_session_host_client,
)
from cartesia_mcp.mcp_http import (
    is_mcp_path,
    mcp_rate_limit_bucket,
    opens_legacy_mcp_session,
)

logger = logging.getLogger("cartesia_mcp.mcp")

# In-memory sessions on one replica. One live session per client bucket.
# At cap, also reclaim idle LRU, else 503. Never evict a hot other client.
MCP_MAX_CONCURRENT_SESSIONS = 1024

# Reclaim idle SSE sessions; SDK default is None (no timeout).
# 30 minutes covers a paused agent turn. Live sessions stay well under the cap.
MCP_SESSION_IDLE_TIMEOUT_SECONDS = 30 * 60

_NEW_SESSION_METHODS = frozenset({"GET", "POST"})

_bound_session_manager: StreamableHTTPSessionManager | None = None


def active_session_count(session_manager: StreamableHTTPSessionManager) -> int:
    return len(session_manager._server_instances)


def bound_session_count() -> int:
    if _bound_session_manager is None:
        return 0
    return active_session_count(_bound_session_manager)


def configure_hosted_session_manager(
    session_manager: StreamableHTTPSessionManager,
) -> None:
    global _bound_session_manager
    _bound_session_manager = session_manager
    session_manager.session_idle_timeout = MCP_SESSION_IDLE_TIMEOUT_SECONDS


def _dogstatsd_addr() -> tuple[str, int] | None:
    url = os.environ.get("DD_DOGSTATSD_URL")
    if not url:
        return None
    parsed = urlparse(url)
    if parsed.hostname is None:
        return None
    return parsed.hostname, parsed.port or 8125


def _dogstatsd_tags() -> str:
    tags = ["service:mcp-cartesia-ai"]
    env = os.environ.get("DD_ENV")
    if env:
        tags.append(f"env:{env}")
    return ",".join(tags)


def _dogstatsd_send(
    metric: str,
    value: float,
    kind: str,
    extra_tags: list[str] | None = None,
) -> None:
    addr = _dogstatsd_addr()
    if addr is None:
        return
    tags = _dogstatsd_tags()
    if extra_tags:
        tags = f"{tags},{','.join(extra_tags)}"
    payload = f"{metric}:{value}|{kind}|#{tags}\n"
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setblocking(False)
        sock.sendto(payload.encode("utf-8"), addr)
        sock.close()
    except OSError:
        return


_TOOL_CALL_OUTCOMES = frozenset(
    {"ok", "http_error", "rpc_error", "tool_error", "unknown"}
)
_TOOL_TAG = re.compile(r"^[A-Za-z0-9_]{1,64}$")


def report_tool_call(
    tool: str,
    outcome: str,
    duration_ms: float,
    *,
    mcp_client: str | None = None,
) -> None:
    """Count one tools/call and time it, from request to the server's last response byte."""
    tags = [
        f"tool:{tool if _TOOL_TAG.fullmatch(tool) else 'other'}",
        f"outcome:{outcome if outcome in _TOOL_CALL_OUTCOMES else 'unknown'}",
        f"mcp_client:{dogstatsd_mcp_client_tag(mcp_client)}",
    ]
    _dogstatsd_send("mcp.tool.calls", 1, "c", extra_tags=tags)
    _dogstatsd_send("mcp.tool.duration", round(duration_ms, 1), "d", extra_tags=tags)


_ERROR_CODE_TAG = re.compile(r"^[a-z0-9_]{1,48}$")


def report_upstream_error(
    tool: str,
    status: int | None,
    *,
    error_code: str | None = None,
) -> None:
    """Count a Cartesia API failure behind a tool call. status None = no response."""
    safe_tool = tool if _TOOL_TAG.fullmatch(tool) else "other"
    if status is None:
        status_tag, status_class = "connection", "connection"
    else:
        status_tag, status_class = str(status), f"{status // 100}xx"
    code = (error_code or "").lower()
    safe_code = (
        code if _ERROR_CODE_TAG.fullmatch(code) else ("none" if not code else "other")
    )
    _dogstatsd_send(
        "mcp.tool.upstream_errors",
        1,
        "c",
        extra_tags=[
            f"tool:{safe_tool}",
            f"status:{status_tag}",
            f"status_class:{status_class}",
            f"error_code:{safe_code}",
        ],
    )


def report_owner_activity(activity: str, client_tag: str) -> None:
    """Count an org's first successful tool call from a client.

    ``activity`` is ``activated`` (the first ever) or ``active`` (the first today).
    """
    _dogstatsd_send(
        f"mcp.owners.{activity}", 1, "c", extra_tags=[f"mcp_client:{client_tag}"]
    )


_AUTH_REJECT_REASONS = frozenset({"missing", "invalid", "api_key", "oauth"})


def report_auth_rejected(reason: str, *, mcp_client: str | None = None) -> None:
    """Count a 401 on /mcp. reason:missing is the normal OAuth challenge;
    reason:invalid means a stale or unknown token, a real auth failure."""
    safe_reason = reason if reason in _AUTH_REJECT_REASONS else "invalid"
    _dogstatsd_send(
        "mcp.auth.rejected",
        1,
        "c",
        extra_tags=[
            f"reason:{safe_reason}",
            f"mcp_client:{dogstatsd_mcp_client_tag(mcp_client)}",
        ],
    )


_OAUTH_ERROR_TAG = re.compile(r"^[a-z0-9_]{1,48}$")


def report_oauth_step(
    step: str,
    outcome: str,
    *,
    error: str | None = None,
    client_name: str | None = None,
) -> None:
    """Count one hosted OAuth step (register/authorize/token/connect_complete)."""
    safe_error = "none"
    if error:
        safe_error = error if _OAUTH_ERROR_TAG.fullmatch(error) else "other"
    _dogstatsd_send(
        "mcp.oauth.steps",
        1,
        "c",
        extra_tags=[
            f"step:{step}",
            f"outcome:{outcome}",
            f"error:{safe_error}",
            f"mcp_client:{dogstatsd_mcp_client_tag(client_name)}",
        ],
    )


_HTTP_METHODS = frozenset({"GET", "POST", "DELETE", "HEAD", "OPTIONS"})
_RPC_TAG = re.compile(r"^[A-Za-z0-9_/.]{1,48}$")
_PROTOCOL_VERSION_TAG = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def report_http_request(
    status: int,
    *,
    method: str,
    rpc: str | None,
    auth: str,
    protocol_version: str | None,
    mcp_client: str | None = None,
) -> None:
    """Count one /mcp response. Kept as a metric (15-month retention) so status
    trends outlive the ~7-day log retention. Every tag is bounded."""
    safe_method = method if method in _HTTP_METHODS else "other"
    safe_rpc = "none" if not rpc else rpc if _RPC_TAG.fullmatch(rpc) else "other"
    safe_auth = auth if auth in _AUTH_REJECT_REASONS else "other"
    if not protocol_version:
        safe_version = "none"
    elif _PROTOCOL_VERSION_TAG.fullmatch(protocol_version):
        safe_version = protocol_version
    else:
        safe_version = "other"
    _dogstatsd_send(
        "mcp.http.requests",
        1,
        "c",
        extra_tags=[
            f"status:{status}",
            f"status_class:{status // 100}xx",
            f"method:{safe_method}",
            f"rpc:{safe_rpc}",
            f"auth:{safe_auth}",
            f"protocol_version:{safe_version}",
            f"mcp_client:{dogstatsd_mcp_client_tag(mcp_client)}",
        ],
    )


def report_session_metrics(active: int, *, evicted: int = 0) -> None:
    _dogstatsd_send("mcp.sessions.active", active, "g")
    _dogstatsd_send("mcp.sessions.cap", MCP_MAX_CONCURRENT_SESSIONS, "g")
    if evicted:
        _dogstatsd_send("mcp.sessions.evicted", evicted, "c")


def report_output_directory_metrics(
    *,
    files: int,
    total_bytes: int,
    purged: int = 0,
) -> None:
    """Gauges for hosted OUTPUT_DIRECTORY size; counter when TTL purge deletes files."""
    _dogstatsd_send("mcp.output.files", files, "g")
    _dogstatsd_send("mcp.output.bytes", total_bytes, "g")
    if purged:
        _dogstatsd_send("mcp.output.purged", purged, "c")


def _ensure_dict(session_manager: StreamableHTTPSessionManager, attr: str) -> dict:
    value = getattr(session_manager, attr, None)
    if not isinstance(value, dict):
        value = {}
        setattr(session_manager, attr, value)
    return value


def _last_seen_at(
    session_manager: StreamableHTTPSessionManager,
    session_id: str,
) -> float:
    last_seen = getattr(session_manager, "_session_last_seen", None)
    if not isinstance(last_seen, dict):
        return 0.0
    seen = last_seen.get(session_id)
    if not isinstance(seen, (int, float)):
        return 0.0
    return float(seen)


async def _terminate_session(
    session_manager: StreamableHTTPSessionManager,
    session_id: str,
) -> str | None:
    transport = session_manager._server_instances.pop(session_id, None)
    if transport is None:
        return None
    # `_session_owners` is the SDK principal map; `_session_buckets` is ours.
    for attr in ("_session_owners", "_session_buckets", "_session_last_seen"):
        meta = getattr(session_manager, attr, None)
        if isinstance(meta, dict):
            meta.pop(session_id, None)
    forget_session_host_client(session_id)
    terminate = getattr(transport, "terminate", None)
    if callable(terminate):
        await typing.cast(Callable[[], Awaitable[object]], terminate)()
    return session_id


async def _replace_owned_session(
    session_manager: StreamableHTTPSessionManager,
    bucket: str,
) -> str | None:
    instances = session_manager._server_instances
    buckets = getattr(session_manager, "_session_buckets", None)
    owned = [
        session_id
        for session_id, owner in (buckets.items() if isinstance(buckets, dict) else ())
        if owner == bucket and session_id in instances
    ]
    if not owned:
        return None
    victim = min(
        owned, key=lambda session_id: _last_seen_at(session_manager, session_id)
    )
    return await _terminate_session(session_manager, victim)


async def _evict_idle_session(
    session_manager: StreamableHTTPSessionManager,
) -> str | None:
    idle_deadline = time.monotonic() - MCP_SESSION_IDLE_TIMEOUT_SECONDS
    idle = [
        session_id
        for session_id in session_manager._server_instances
        if _last_seen_at(session_manager, session_id) <= idle_deadline
    ]
    if not idle:
        return None
    victim = min(
        idle, key=lambda session_id: _last_seen_at(session_manager, session_id)
    )
    return await _terminate_session(session_manager, victim)


class McpSessionCapMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        *,
        session_manager: StreamableHTTPSessionManager,
    ) -> None:
        super().__init__(app)
        self._session_manager = session_manager

    async def dispatch(self, request: Request, call_next) -> Response:
        if not is_mcp_path(request.url.path):
            return await call_next(request)

        session_id = request.headers.get(MCP_SESSION_ID_HEADER)
        if session_id is not None:
            if session_id in self._session_manager._server_instances:
                _ensure_dict(self._session_manager, "_session_last_seen")[
                    session_id
                ] = time.monotonic()
            return await call_next(request)

        if request.method not in _NEW_SESSION_METHODS or not opens_legacy_mcp_session(
            request
        ):
            return await call_next(request)

        bucket = mcp_rate_limit_bucket(request)
        active = active_session_count(self._session_manager)
        report_session_metrics(active)
        evicted = await _replace_owned_session(self._session_manager, bucket)
        reason = "replace" if evicted else None
        if evicted is None and active >= MCP_MAX_CONCURRENT_SESSIONS:
            evicted = await _evict_idle_session(self._session_manager)
            if evicted is None:
                return JSONResponse(
                    {
                        "error": "service_unavailable",
                        "error_description": "Too many active MCP sessions",
                    },
                    status_code=503,
                    headers={"Retry-After": "30"},
                )
            reason = "idle"
        if evicted is not None:
            logger.warning(
                json.dumps(
                    {
                        "event": "mcp_session_evicted",
                        "active": active,
                        "cap": MCP_MAX_CONCURRENT_SESSIONS,
                        "evicted": evicted,
                        "reason": reason,
                    },
                    separators=(",", ":"),
                )
            )
            # Same-client replace is expected below cap. The reconnect-storm
            # monitor pages on mcp.sessions.evicted; only idle-at-cap is that signal.
            report_session_metrics(
                active_session_count(self._session_manager),
                evicted=1 if reason == "idle" else 0,
            )

        response = await call_next(request)
        created = response.headers.get(MCP_SESSION_ID_HEADER)
        if created:
            _ensure_dict(self._session_manager, "_session_buckets")[created] = bucket
            _ensure_dict(self._session_manager, "_session_last_seen")[created] = (
                time.monotonic()
            )
        return response
