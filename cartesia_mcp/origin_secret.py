"""Check the Cloudflare origin secret on hosted MCP and OAuth routes."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

logger = logging.getLogger("cartesia_mcp.mcp")

_HEADER = "x-origin-secret"
_PROTECTED = {
    "/mcp",
    "/mcp-claude",
    "/authorize",
    "/token",
    "/register",
    "/revoke",
}


def _protected(path: str) -> bool:
    path = path.rstrip("/") or "/"
    if path in _PROTECTED:
        return True
    return path.startswith("/.well-known/oauth-") or path.startswith("/internal/oauth/")


def expected_secret() -> str | None:
    value = os.environ.get("MCP_ORIGIN_SECRET", "").strip()
    return value or None


def enforce_origin_secret() -> bool:
    return os.environ.get("MCP_ORIGIN_SECRET_ENFORCE", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def origin_secret_ok(request: Request) -> bool:
    expected = expected_secret()
    provided = request.headers.get(_HEADER)
    if not expected or not provided:
        return False
    return hmac.compare_digest(
        hashlib.sha256(provided.encode()).digest(),
        hashlib.sha256(expected.encode()).digest(),
    )


class OriginSecretMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        if expected_secret() is None or not _protected(request.url.path):
            return await call_next(request)
        if origin_secret_ok(request):
            return await call_next(request)
        logger.warning(
            "origin secret rejected path=%s enforce=%s",
            request.url.path,
            enforce_origin_secret(),
        )
        if enforce_origin_secret():
            return JSONResponse({"error": "forbidden"}, status_code=403)
        return await call_next(request)
