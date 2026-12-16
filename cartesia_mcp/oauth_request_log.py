"""Log one outcome line per hosted OAuth step, so failed sign-ins show in Datadog.

/mcp requests log `mcp_request`, but a client that never finishes OAuth never
reaches /mcp. This logs `mcp_oauth` for /register, /authorize, /token and the
Connect page's completion call, with the OAuth error code when one is returned.
It never logs codes, tokens, secrets or credentials.
"""

from __future__ import annotations

import json
import logging
from urllib.parse import parse_qs, urlparse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from cartesia_mcp.mcp_http import request_user_agent
from cartesia_mcp.mcp_request_log import _json_body_and_response
from cartesia_mcp.mcp_session_guard import report_oauth_step
from cartesia_mcp.oauth_store import oauth_store

logger = logging.getLogger("cartesia_mcp.mcp")

OAUTH_STEPS: dict[str, str] = {
    "/register": "register",
    "/authorize": "authorize",
    "/token": "token",
    "/internal/oauth/complete": "connect_complete",
}

_MAX_FIELD_LEN = 128


def oauth_step(path: str) -> str | None:
    return OAUTH_STEPS.get(path.rstrip("/") or "/")


def _short(value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return value[:_MAX_FIELD_LEN]


def _first(params: dict[str, list[str]], key: str) -> str | None:
    values = params.get(key)
    return _short(values[0]) if values else None


def _error_from_json(body: bytes | None) -> str | None:
    if not body:
        return None
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if isinstance(payload, dict):
        return _short(payload.get("error"))
    return None


def _error_from_redirect(response: Response) -> str | None:
    location = response.headers.get("location")
    if not location:
        return None
    return _first(parse_qs(urlparse(location).query), "error")


def _client_name(client_id: str | None) -> str | None:
    if client_id is None:
        return None
    try:
        client = oauth_store.get_client(client_id)
    except Exception:  # never let logging break sign-in
        return None
    return _short(client.client_name) if client is not None else None


class OAuthRequestLogMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        step = oauth_step(request.url.path)
        if step is None:
            return await call_next(request)

        params: dict[str, list[str]] = parse_qs(request.url.query)
        if request.method == "POST" and step in ("authorize", "token"):
            content_type = request.headers.get("content-type", "")
            if "application/x-www-form-urlencoded" in content_type:
                body = await request.body()
                params = {**params, **parse_qs(body.decode("utf-8", "replace"))}

        response = await call_next(request)

        error: str | None = None
        if response.status_code >= 400:
            body, response = await _json_body_and_response(response)
            error = _error_from_json(body) or f"http_{response.status_code}"
        elif step == "authorize":
            error = _error_from_redirect(response)

        client_id = _first(params, "client_id")
        client_name = _client_name(client_id)
        outcome = "error" if error else "ok"
        report_oauth_step(step, outcome, error=error, client_name=client_name)
        fields: dict[str, object] = {
            "event": "mcp_oauth",
            "step": step,
            "method": request.method,
            "status": response.status_code,
            "outcome": outcome,
            "error": error,
            "grant_type": _first(params, "grant_type") if step == "token" else None,
            "client_id": client_id,
            "client_name": client_name,
            "user_agent": request_user_agent(request),
        }
        logger.info(json.dumps(fields, separators=(",", ":")))
        return response
