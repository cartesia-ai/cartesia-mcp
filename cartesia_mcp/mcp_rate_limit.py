"""Rate limiting for hosted Streamable HTTP /mcp."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from cartesia_mcp.mcp_http import (
    is_mcp_path,
    jsonrpc_method_from_body,
    mcp_rate_limit_bucket,
    opens_legacy_mcp_session,
)
from cartesia_mcp.oauth_store import oauth_store
from cartesia_mcp.register_rate_limit import client_ip

# Documented in README "Hosted sessions and rate limits" — update both together.

# General /mcp burst. Agents fan out parallel tool calls, so this sits well above one
# call per second; reconnect storms still need initialize-specific limits below.
MCP_RATE_LIMIT = 100
MCP_RATE_WINDOW_SECONDS = 10

# Secondary IP bucket so one egress cannot spread load across many API keys. Hosted
# clients such as claude.ai share egress IPs across customers, so keep it a few
# multiples of MCP_RATE_LIMIT.
MCP_IP_RATE_LIMIT = 300
MCP_IP_RATE_WINDOW_SECONDS = 10

# New session handshakes are expensive; keep well below general /mcp throughput.
MCP_INITIALIZE_RATE_LIMIT = 5
MCP_INITIALIZE_RATE_WINDOW_SECONDS = 60
MCP_INITIALIZE_IP_RATE_LIMIT = 15


def _too_many_requests(retry_after: int, description: str) -> JSONResponse:
    return JSONResponse(
        {
            "error": "too_many_requests",
            "error_description": description,
        },
        status_code=429,
        headers={"Retry-After": str(retry_after)},
    )


class McpRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method not in ("GET", "POST", "DELETE") or not is_mcp_path(
            request.url.path
        ):
            return await call_next(request)

        ip = client_ip(request)
        bucket = mcp_rate_limit_bucket(request)

        if bucket.startswith("tok:"):
            ip_count = oauth_store.increment_mcp_attempts(
                f"allip:{ip}",
                window_seconds=MCP_IP_RATE_WINDOW_SECONDS,
            )
            if ip_count > MCP_IP_RATE_LIMIT:
                return _too_many_requests(
                    MCP_IP_RATE_WINDOW_SECONDS,
                    "MCP request rate limit exceeded for this IP",
                )

        count = oauth_store.increment_mcp_attempts(
            bucket,
            window_seconds=MCP_RATE_WINDOW_SECONDS,
        )
        if count > MCP_RATE_LIMIT:
            return _too_many_requests(
                MCP_RATE_WINDOW_SECONDS,
                "MCP request rate limit exceeded",
            )

        if (
            request.method == "POST"
            and opens_legacy_mcp_session(request)
            # Hosted /mcp is stateless: count every handshake, whatever
            # mcp-session-id header the client sends.
            and jsonrpc_method_from_body(await request.body()) == "initialize"
        ):
            init_count = oauth_store.increment_mcp_attempts(
                f"init:{bucket}",
                window_seconds=MCP_INITIALIZE_RATE_WINDOW_SECONDS,
            )
            if init_count > MCP_INITIALIZE_RATE_LIMIT:
                return _too_many_requests(
                    MCP_INITIALIZE_RATE_WINDOW_SECONDS,
                    "MCP initialize rate limit exceeded",
                )

            if bucket.startswith("tok:"):
                ip_init_count = oauth_store.increment_mcp_attempts(
                    f"initallip:{ip}",
                    window_seconds=MCP_INITIALIZE_RATE_WINDOW_SECONDS,
                )
                if ip_init_count > MCP_INITIALIZE_IP_RATE_LIMIT:
                    return _too_many_requests(
                        MCP_INITIALIZE_RATE_WINDOW_SECONDS,
                        "MCP initialize rate limit exceeded for this IP",
                    )

        return await call_next(request)
