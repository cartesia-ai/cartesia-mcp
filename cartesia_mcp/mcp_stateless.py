"""Hosted /mcp runs stateless: refuse the server-initiated SSE stream with 405."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from cartesia_mcp.mcp_http import is_mcp_path, opens_legacy_mcp_session

# Streamable HTTP: a server without a GET stream MUST answer 405; a server that
# does not let clients end sessions MAY answer DELETE with 405. Clients then stop
# retrying instead of reconnecting in a loop.
_NO_STREAM_METHODS = frozenset({"GET", "DELETE"})


class StatelessMcpMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        if (
            request.method in _NO_STREAM_METHODS
            and is_mcp_path(request.url.path)
            and opens_legacy_mcp_session(request)
        ):
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32000,
                        "message": "Method Not Allowed: this server has no "
                        "server-initiated stream; use POST",
                    },
                },
                status_code=405,
                headers={"Allow": "POST"},
            )
        return await call_next(request)
